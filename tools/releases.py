import argparse
import hashlib
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path


def run(*args, check=True, binary=False):
    return subprocess.run(args, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=not binary)


def git(*args):
    return run('git', *args).stdout.strip()


def validate_registry(registry):
    if registry.get('schema') != 1 or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', registry.get('repository', '')):
        raise ValueError('Invalid release registry')
    records = registry['releases']
    ids, tags, branches = set(), set(), set()
    for record in records:
        for key in ('firmware', 'companion'):
            value = record.get(key)
            if value is not None and not re.fullmatch(r'\d+(?:\.\d+)*', value):
                raise ValueError('Invalid component version')
        expected = 'v' + record['firmware'] + ('-v' + record['companion'] if record['companion'] else '')
        if record['id'] != expected or record['tag'] != 'release-' + expected:
            raise ValueError('Release identifier mismatch')
        expected_branch = 'main' if record['id'] == registry['current'] else 'archive/' + expected
        if record['branch'] != expected_branch or record['id'] in ids or record['tag'] in tags or record['branch'] in branches:
            raise ValueError('Duplicate or incorrect release branch/tag')
        ids.add(record['id'])
        tags.add(record['tag'])
        branches.add(record['branch'])
    if registry['current'] not in ids or not any(r['branch'] == 'main' for r in records):
        raise ValueError('Missing current release')
    for record in registry.get('extra_archives', []):
        if not re.fullmatch(r'archive/[A-Za-z0-9_.-]+', record.get('branch', '')) or not re.fullmatch(r'[A-Za-z0-9_.-]+', record.get('tag', '')):
            raise ValueError('Invalid additional archive')
        if record['branch'] in branches or record['tag'] in tags:
            raise ValueError('Duplicate additional archive')
        branches.add(record['branch'])
        tags.add(record['tag'])
    return records


def source_files(record):
    return ['Pico/v' + record['firmware']] + (['PC/v' + record['companion']] if record['companion'] else [])


def checked_archive(record):
    ref = record['tag']
    git('rev-parse', '--verify', ref + '^{commit}')
    data = run('git', 'archive', '--format=zip', ref, binary=True).stdout
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = {info.filename: (info, archive.read(info)) for info in archive.infolist() if not info.is_dir()}
    forbidden_names = {'vault-a.json', 'vault-b.json', 'vault_meta.json', 'vault_data.json', 'vault-pairing.json', 'write.pending', '.env'}
    for name, (info, contents) in files.items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or any(p in ('.venv', '__pycache__', '.pytest_cache', '.git', 'private', 'exports', 'sd-data') for p in path.parts):
            raise ValueError('Disallowed archive path: ' + name)
        if path.name in forbidden_names or path.suffix in ('.pyc', '.key', '.pem') or path.name.startswith('.env.'):
            raise ValueError('Runtime/private artifact: ' + name)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ValueError('Symlink not supported: ' + name)
        if re.search(rb'gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', contents):
            raise ValueError('Possible private token/key: ' + name)
    for prefix in ('Pico/', 'PC/'):
        actual = {name.split('/')[1] for name in files if name.startswith(prefix)}
        expected = {Path(p).name for p in source_files(record) if p.startswith(prefix)}
        if actual != expected:
            raise ValueError('Version folders do not match release: ' + ref)
    if 'RELEASE.md' not in files or 'CHANGELOG.md' not in files:
        raise ValueError('Release notes or changelog missing: ' + ref)
    return files


def build(record, output):
    files = checked_archive(record)
    folder = output / record['tag']
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'RELEASE.md').write_bytes(files['RELEASE.md'][1])
    manifest = ''.join(hashlib.sha256(data).hexdigest() + '  ' + name + '\n' for name, (_, data) in sorted(files.items()) if name != 'CHECKSUMS.sha256')
    target = folder / ('Bit-warden-analog-' + record['tag'] + '.zip')
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, (info, data) in sorted(files.items()):
            if name != 'CHECKSUMS.sha256':
                archive.writestr(info, data)
        info = zipfile.ZipInfo('CHECKSUMS.sha256', (2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        archive.writestr(info, manifest)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    sums = folder / 'SHA256SUMS.txt'
    sums.write_text(digest + '  ' + target.name + '\n')
    return target, sums, folder / 'RELEASE.md'


def archive_branches(registry, records):
    for record in records + registry.get('extra_archives', []):
        if record.get('id') == registry['current']:
            continue
        target = git('rev-parse', record['tag'] + '^{commit}')
        existing = run('git', 'rev-parse', '--verify', 'refs/heads/' + record['branch'], check=False)
        if existing.returncode:
            git('branch', record['branch'], target)
        elif existing.stdout.strip() != target:
            raise ValueError('Archive branch differs from frozen tag: ' + record['branch'])


def publish(registry, records, packages):
    if git('status', '--porcelain'):
        raise ValueError('Publication requires a clean checkout')
    if git('branch', '--show-current') != 'main':
        raise ValueError('Publish from main')
    current = next(r for r in records if r['id'] == registry['current'])
    if git('rev-parse', current['tag'] + '^{commit}') != git('rev-parse', 'HEAD'):
        raise ValueError('Current release tag must point to main HEAD')
    remote = git('remote', 'get-url', 'origin')
    repository = registry['repository']
    if remote not in ('https://github.com/' + repository + '.git', 'git@github.com:' + repository + '.git'):
        raise ValueError('Origin does not match release registry')
    git('fetch', 'origin', 'main')
    git('merge-base', '--is-ancestor', 'origin/main', 'main')
    all_refs = records + registry.get('extra_archives', [])
    refs = ['refs/heads/main'] + ['refs/heads/' + r['branch'] for r in all_refs if r['branch'] != 'main'] + ['refs/tags/' + r['tag'] for r in all_refs]
    git('push', '--atomic', 'origin', *refs)
    for record, package in zip(records, packages):
        target, sums, notes = package
        title = 'Firmware v' + record['firmware'] + (' + Companion v' + record['companion'] if record['companion'] else '')
        exists = run('gh', 'release', 'view', record['tag'], '--repo', repository, check=False)
        latest = '--latest=true' if record['id'] == registry['current'] else '--latest=false'
        if exists.returncode:
            run('gh', 'release', 'create', record['tag'], str(target), str(sums), '--repo', repository, '--verify-tag', '--title', title, '--notes-file', str(notes), latest)
        else:
            run('gh', 'release', 'edit', record['tag'], '--repo', repository, '--title', title, '--notes-file', str(notes), latest)
            run('gh', 'release', 'upload', record['tag'], str(target), str(sums), '--repo', repository, '--clobber')
        metadata = json.loads(run('gh', 'api', 'repos/' + repository + '/releases/tags/' + record['tag']).stdout)
        expected = {p.name: 'sha256:' + hashlib.sha256(p.read_bytes()).hexdigest() for p in (target, sums)}
        actual = {a['name']: a.get('digest') for a in metadata['assets']}
        if any(actual.get(name) != digest for name, digest in expected.items()):
            raise ValueError('Uploaded asset digest mismatch: ' + record['tag'])
        print('Published and verified ' + record['tag'], flush=True)


def main():
    parser = argparse.ArgumentParser(description='Build and verify release archives locally; publish only with --publish.')
    parser.add_argument('--output', type=Path, required=True, help='Asset directory outside this checkout')
    parser.add_argument('--publish', action='store_true', help='Push main/archive branches/tags and create or refresh GitHub Releases')
    args = parser.parse_args()
    root = Path(git('rev-parse', '--show-toplevel')).resolve()
    if Path.cwd().resolve() != root:
        raise ValueError('Run from the repository root')
    if args.output.resolve().is_relative_to(root):
        raise ValueError('Keep generated assets outside the source checkout')
    registry = json.loads((root / 'RELEASES.json').read_text())
    records = validate_registry(registry)
    archive_branches(registry, records)
    packages = [build(record, args.output.resolve()) for record in records]
    print('Verified and built ' + str(len(records)) + ' release packages locally.')
    if args.publish:
        publish(registry, records, packages)
    else:
        print('No network writes. Add --publish only when publication is authorized.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, subprocess.CalledProcessError, OSError) as exc:
        raise SystemExit(str(exc))
