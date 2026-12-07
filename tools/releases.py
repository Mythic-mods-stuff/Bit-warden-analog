import argparse
import copy
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path


def run(*args, check=True):
    return subprocess.run(args, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def git(*args):
    return run('git', *args).stdout.strip()


def validate_registry(registry):
    if registry.get('schema') != 2 or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', registry.get('repository', '')):
        raise ValueError('Invalid release registry')
    records = registry['releases']
    ids, tags = set(), set()
    for record in records:
        if not re.fullmatch(r'\d+(?:\.\d+)*', record.get('firmware', '')):
            raise ValueError('Invalid firmware version')
        if record.get('companion') is not None and not re.fullmatch(r'\d+(?:\.\d+)*', record['companion']):
            raise ValueError('Invalid companion version')
        expected = 'v' + record['firmware'] + ('-v' + record['companion'] if record['companion'] else '')
        pattern = re.escape('release-' + expected) + r'(?:-source-r[1-9][0-9]*)?'
        if record['id'] != expected or not re.fullmatch(pattern, record['tag']):
            raise ValueError('Release identifier/tag mismatch')
        if 'branch' in record or record['id'] in ids or record['tag'] in tags:
            raise ValueError('Duplicate release or obsolete archive branch')
        if record.get('previous_tag') and not re.fullmatch(pattern, record['previous_tag']):
            raise ValueError('Invalid previous packaging tag')
        ids.add(record['id'])
        tags.add(record['tag'])
    if registry['current'] not in ids or registry.get('extra_archives'):
        raise ValueError('Missing current release or obsolete archive branches')
    return records


def source_files(record):
    return ['Pico/v' + record['firmware']] + (['PC/v' + record['companion']] if record['companion'] else [])


def verify_source_tree(record):
    ref = record['tag']
    git('rev-parse', '--verify', ref + '^{commit}')
    files = git('ls-tree', '-r', '--name-only', ref).splitlines()
    for prefix in ('Pico/', 'PC/'):
        actual = {name.split('/')[1] for name in files if name.startswith(prefix)}
        expected = {Path(p).name for p in source_files(record) if p.startswith(prefix)}
        if actual != expected:
            raise ValueError('Source folders do not match release: ' + ref)
    for path in files:
        parts = Path(path).parts
        if any(p in ('.venv', '__pycache__', '.git', 'private', 'exports', 'sd-data') for p in parts) or Path(path).name in ('vault-a.json', 'vault-b.json', 'vault-pairing.json', '.env'):
            raise ValueError('Runtime/private artifact in release: ' + path)
    return files


def component_archive(record, component):
    version = record[component]
    prefix = ('Pico/' if component == 'firmware' else 'PC/') + 'v' + version
    data = subprocess.check_output(['git', 'archive', '--format=zip', record['tag'], '--', prefix])
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return [(info, archive.read(info)) for info in archive.infolist() if not info.is_dir()]


def build_downloads(record, output):
    folder = output / record['tag']
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for component in ('firmware', 'companion'):
        version = record.get(component)
        if version is None:
            continue
        prefix = ('Pico/' if component == 'firmware' else 'PC/') + 'v' + version
        label = 'Firmware' if component == 'firmware' else 'Companion'
        target = folder / (label + '-v' + version + '.zip')
        files = component_archive(record, component)
        with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for original, data in files:
                path = Path(original.filename).relative_to(prefix)
                if any(part in ('baseline', 'tests', '__pycache__', '.venv', 'System Volume Information') for part in path.parts):
                    continue
                if path.name.startswith('changes-from-') or path.name in ('.gitignore', 'boot_out.txt'):
                    continue
                if path.parts[0] == 'docs' and path.name not in ('setup.md', 'current-build.md', 'rollback.md', 'validation.md', 'display-contract.md'):
                    continue
                if component == 'companion' and str(path) == 'update.sh':
                    data = ('#!/usr/bin/env bash\nset -euo pipefail\napp_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"\nexec "$app_dir/../../Pico/v' + record['firmware'] + '/update.sh" "$@"\n').encode()
                info = copy.copy(original)
                info.filename = 'Bit-warden-analog/' + original.filename
                if path.name in ('update.sh', 'run.sh'):
                    info.external_attr = 0o100755 << 16
                archive.writestr(info, data)
            guide = '# ' + label + ' v' + version + '\n\nExtract this ZIP. If downloading both components, extract both into the same location so their Bit-warden-analog folders merge. Existing files can be replaced when they belong to the same selected release.\n\n'
            if component == 'firmware':
                if version in ('1', '1.1'):
                    guide += 'Historical prototype source and libraries only. No safe automatic installer is provided. Review the source and preserve a backup before considering installation.\n'
                else:
                    guide += 'Close the companion. Hold the encoder button while connecting USB to enter maintenance. From the extracted Bit-warden-analog folder run:\n\n```sh\n./' + prefix + '/update.sh --dry-run\n./' + prefix + '/update.sh\n```\n\nUse --target /your/CIRCUITPY for another mount point. Eject drives and reconnect normally. Do not format the SD card. Read ' + prefix + '/README.md and its rollback instructions before downgrading. Older firmware may reject newer entry metadata; follow the selected release’s rollback instructions.\n'
            else:
                if any(original.filename == prefix + '/install-deps.sh' for original, data in files):
                    guide += 'On Linux, from the extracted Bit-warden-analog folder install system dependencies and prepare the companion environment with:\n\n```sh\n./' + prefix + '/install-deps.sh\n./' + prefix + '/run.sh\n```\n\nSee ' + prefix + '/docs/setup.md for supported package managers and serial permissions. Do not run as root. '
                else:
                    guide += 'On native Arch Linux install Python, GTK4 and PyGObject if missing. From the extracted Bit-warden-analog folder run:\n\n```sh\n./' + prefix + '/run.sh\n```\n\nThis launcher creates its own Python environment. Read ' + prefix + '/README.md and docs/setup.md when present. Do not run as root. '
                guide += 'Hardware updating also requires the firmware ZIP from this same release, extracted beside this component. The packaged update.sh points to that exact firmware version; application implementation files remain unchanged.\n'
            guide += '\nThese component ZIPs omit tests, prototype baseline copies and administrative history. GitHub Source code downloads retain the complete original tagged tree. No UF2 or compiled desktop binary is implied; firmware uses the existing CircuitPython installation and the companion is a Python/GTK app.\n'
            info = zipfile.ZipInfo('Bit-warden-analog/' + label.upper() + '-START-HERE.md', (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            archive.writestr(info, guide)
        results.append(target)
    return results


def release_notes(registry, record):
    url = 'https://github.com/' + registry['repository']
    title = 'Firmware v' + record['firmware'] + (' + Companion v' + record['companion'] if record['companion'] else '')
    text = '# ' + title + '\n\n' + record['summary'] + '\n\n'
    download = url + '/releases/download/' + record['tag'] + '/'
    text += '## Downloads\n\n| Component | Download |\n|---|---|\n'
    text += '| Firmware v' + record['firmware'] + ' | **[Download Firmware-v' + record['firmware'] + '.zip](' + download + 'Firmware-v' + record['firmware'] + '.zip)** |\n'
    if record['companion']:
        text += '| Companion v' + record['companion'] + ' | **[Download Companion-v' + record['companion'] + '.zip](' + download + 'Companion-v' + record['companion'] + '.zip)** |\n'
    else:
        text += '| Companion | No companion existed for this version. |\n'
    text += '\nChoose the named firmware/app ZIP above or under Assets. Extract both into the same location when using both; their Bit-warden-analog folders merge. Each ZIP contains a START-HERE guide. These are CircuitPython source and a Linux Python/GTK app, not UF2/Windows installers. **Source code (zip)** and **Source code (tar.gz)** remain available for the complete tagged repository and tests.\n\n## Install\n\n'
    firmware = 'Pico/v' + record['firmware']
    if record['firmware'] not in ('1', '1.1'):
        text += '- [Firmware instructions](' + url + '/blob/' + record['tag'] + '/' + firmware + '/README.md).\n'
        text += '- Existing compatible vault: close the app, hold the encoder button while connecting USB for maintenance, then run `./' + firmware + '/update.sh --dry-run` followed by `./' + firmware + '/update.sh`. Eject drives and reconnect normally.\n'
    else:
        text += '- Historical prototype: source and libraries are preserved, but no safe automatic installer or complete original README was preserved. Review before using on a live device.\n'
    if record['companion']:
        companion = 'PC/v' + record['companion']
        text += '- [Companion instructions](' + url + '/blob/' + record['tag'] + '/' + companion + '/README.md). Launch `./' + companion + '/run.sh` with Python/GTK4/PyGObject installed.\n'
    text += '\nUse the firmware updater directly; a historical companion wrapper may still target its original base firmware. Do not downgrade without checking storage compatibility and preserving a known-good backup. Older firmware may reject newer entry metadata; read this release’s recovery/rollback instructions before downgrading. Unlock stays on the Pico.\n\n'
    if record['id'] == registry['current']:
        text += record.get('validation', 'See the version documentation for executed validation and remaining hardware checks.') + '\n'
        if record.get('previous_tag'):
            text += record.get('refresh_summary', 'This packaging refresh removes administrative reports and duplicate baselines without changing implementation files. The original release tag remains preserved.') + '\n'
    else:
        text += 'Retrospectively packaged from preserved source; original dates and hardware acceptance are not reconstructed. Historical source/documentation remains unchanged at its immutable tag. Use the current release for normal installation.\n'
    return title, text


def publish(registry, records, output):
    if git('status', '--porcelain'):
        raise ValueError('Publication requires a clean checkout')
    if git('branch', '--show-current') != 'main':
        raise ValueError('Publish from main')
    current = next(r for r in records if r['id'] == registry['current'])
    git('merge-base', '--is-ancestor', current['tag'], 'HEAD')
    if git('diff', '--name-only', current['tag'], 'HEAD', '--', *source_files(current)):
        raise ValueError('Current implementation/package differs from the release tag; tag the new source before publishing')
    run(sys.executable, str(Path(__file__).with_name('source_counts.py')), '--check')
    repository = registry['repository']
    remote = git('remote', 'get-url', 'origin')
    if remote not in ('https://github.com/' + repository + '.git', 'git@github.com:' + repository + '.git'):
        raise ValueError('Origin does not match registry')
    git('fetch', 'origin', 'main')
    git('merge-base', '--is-ancestor', 'origin/main', 'main')
    refs = ['refs/heads/main'] + ['refs/tags/' + r['tag'] for r in records]
    preserved = [registry.get('legacy_tag')] + [r.get('previous_tag') for r in records]
    refs += ['refs/tags/' + tag for tag in preserved if tag and 'refs/tags/' + tag not in refs]
    git('push', '--atomic', 'origin', *refs)
    for record in records:
        title, text = release_notes(registry, record)
        path = output / (record['tag'] + '.md')
        exists = run('gh', 'release', 'view', record['tag'], '--repo', repository, check=False)
        old_tag = record['tag']
        if exists.returncode and record.get('previous_tag'):
            old_tag = record['previous_tag']
            exists = run('gh', 'release', 'view', old_tag, '--repo', repository, check=False)
        latest = '--latest=true' if record['id'] == registry['current'] else '--latest=false'
        if exists.returncode:
            run('gh', 'release', 'create', record['tag'], '--repo', repository, '--verify-tag', '--title', title, '--notes-file', str(path), latest)
        else:
            run('gh', 'release', 'edit', old_tag, '--repo', repository, '--tag', record['tag'], '--verify-tag', '--title', title, '--notes-file', str(path), latest)
        data = json.loads(run('gh', 'api', 'repos/' + repository + '/releases/tags/' + record['tag']).stdout)
        for asset in data['assets']:
            if asset['name'] == 'SHA256SUMS.txt' or (asset['name'].startswith('Bit-warden-analog-release-') and asset['name'].endswith('.zip')):
                run('gh', 'api', '--method', 'DELETE', 'repos/' + repository + '/releases/assets/' + str(asset['id']))
        packages = build_downloads(record, output)
        if packages:
            run('gh', 'release', 'upload', record['tag'], *[str(path) for path in packages], '--repo', repository, '--clobber')
        data = json.loads(run('gh', 'api', 'repos/' + repository + '/releases/tags/' + record['tag']).stdout)
        actual = {a['name']: a.get('digest') for a in data['assets']}
        for package in packages:
            expected = 'sha256:' + hashlib.sha256(package.read_bytes()).hexdigest()
            if actual.get(package.name) != expected:
                raise ValueError('Uploaded asset checksum mismatch: ' + package.name)
        print('Uploaded and verified downloads for ' + record['tag'], flush=True)


def main():
    parser = argparse.ArgumentParser(description='Prepare named firmware/companion downloads and release notes from immutable tags.')
    parser.add_argument('--output', required=True, type=Path, help='Download/notes directory outside the checkout')
    parser.add_argument('--publish', action='store_true', help='Push main/tags and update GitHub Releases when authorized')
    args = parser.parse_args()
    root = Path(git('rev-parse', '--show-toplevel')).resolve()
    if Path.cwd().resolve() != root or args.output.resolve().is_relative_to(root):
        raise ValueError('Run from the repository root; keep notes outside the checkout')
    registry = json.loads((root / '.github/releases.json').read_text())
    records = validate_registry(registry)
    run(sys.executable, str(root / 'tools/source_counts.py'), '--check')
    args.output.mkdir(parents=True, exist_ok=True)
    for record in records:
        verify_source_tree(record)
        (args.output / (record['tag'] + '.md')).write_text(release_notes(registry, record)[1])
        build_downloads(record, args.output)
    print('Verified ' + str(len(records)) + ' releases and built firmware/companion downloads. No branches created.', flush=True)
    if args.publish:
        publish(registry, records, args.output)
    else:
        print('No network writes; --publish requires user authorization.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
