import copy
import importlib.util
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('releases', Path(__file__).resolve().parents[1] / 'releases.py')
releases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(releases)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.registry = {'schema': 1, 'repository': 'owner/repo', 'current': 'v2.8-v0.8', 'releases': [{'id': 'v2.8-v0.8', 'tag': 'release-v2.8-v0.8', 'firmware': '2.8', 'companion': '0.8', 'branch': 'main', 'summary': 'Example'}]}
        self.record = self.registry['releases'][0]

    def test_registry_rejects_duplicate_and_conflicting_release_names(self):
        releases.validate_registry(self.registry)
        for change in ('duplicate', 'branch', 'tag', 'path'):
            registry = copy.deepcopy(self.registry)
            if change == 'duplicate':
                registry['releases'].append(copy.deepcopy(self.record))
            elif change == 'path':
                registry['releases'][0]['firmware'] = '../../private'
            else:
                registry['releases'][0][change] = 'wrong'
            with self.assertRaises(ValueError):
                releases.validate_registry(registry)

    def test_extra_archive_cannot_escape_namespace_or_duplicate_release(self):
        for branch in ('main', 'archive/../private', 'archive/a b'):
            registry = dict(self.registry, extra_archives=[{'branch': branch, 'tag': 'archive-tag'}])
            with self.assertRaises(ValueError):
                releases.validate_registry(registry)

    def archive(self, extra=None):
        files = {'Pico/v2.8/firmware/code.py': b'pass\n', 'PC/v0.8/run.sh': b'exit 0\n', 'RELEASE.md': b'Notes\n', 'CHANGELOG.md': b'Changes\n'}
        files.update(extra or {})
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return stream.getvalue()

    def check(self, data):
        with patch.object(releases, 'git', return_value='commit'), patch.object(releases, 'run') as run:
            run.return_value.stdout = data
            return releases.checked_archive(self.record)

    def test_archive_rejects_old_versions_and_private_runtime_records(self):
        self.assertEqual(len(self.check(self.archive())), 4)
        for name in ('Pico/v2.7/firmware/code.py', 'private/key.txt', '.venv/example', 'Pico/v2.8/vault-a.json', '../escape'):
            with self.assertRaises(ValueError):
                self.check(self.archive({name: b'dummy'}))

    def test_archive_rejects_private_key_markers(self):
        with self.assertRaises(ValueError):
            self.check(self.archive({'example.txt': b'-----BEGIN ' + b'PRIVATE KEY-----'}))

    def test_build_creates_verifiable_member_checksums_and_asset_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            files = self.check(self.archive())
            with patch.object(releases, 'checked_archive', return_value=files):
                zip_path, sums, notes = releases.build(self.record, Path(temporary))
            digest, name = sums.read_text().strip().split('  ', 1)
            self.assertEqual(name, zip_path.name)
            self.assertEqual(digest, releases.hashlib.sha256(zip_path.read_bytes()).hexdigest())
            self.assertEqual(notes.read_bytes(), b'Notes\n')
            with zipfile.ZipFile(zip_path) as archive:
                manifest = archive.read('CHECKSUMS.sha256').decode()
                for line in manifest.splitlines():
                    digest, name = line.split('  ', 1)
                    self.assertEqual(digest, releases.hashlib.sha256(archive.read(name)).hexdigest())

    def test_archive_branch_conflict_is_not_overwritten(self):
        old = dict(self.record, id='old', tag='old-tag', branch='archive/old')
        with patch.object(releases, 'git', return_value='expected'), patch.object(releases, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = 'conflict'
            with self.assertRaises(ValueError):
                releases.archive_branches(self.registry, [old])

    def test_publication_refuses_dirty_checkout_before_remote_action(self):
        with patch.object(releases, 'git', return_value=' M code.py') as git, patch.object(releases, 'run') as run:
            with self.assertRaises(ValueError):
                releases.publish(self.registry, [self.record], [])
            git.assert_called_once_with('status', '--porcelain')
            run.assert_not_called()

    def test_published_registry_covers_all_original_numbered_versions(self):
        root = Path(__file__).resolve().parents[2]
        registry = json.loads((root / 'RELEASES.json').read_text())
        records = releases.validate_registry(registry)
        self.assertGreaterEqual(len(records), 19)
        self.assertTrue({'1', '1.1', '2', '2.01', '2.02', '2.1', '2.2', '2.3', '2.4', '2.5', '2.5.1', '2.6', '2.7', '2.7.1', '2.7.2', '2.8'}.issubset({r['firmware'] for r in records}))
        self.assertTrue({'0.1', '0.2', '0.3', '0.3.1', '0.4', '0.4.1', '0.4.2', '0.5', '0.6', '0.7', '0.8'}.issubset({r['companion'] for r in records if r['companion']}))


if __name__ == '__main__':
    unittest.main()
