import copy
import importlib.util
import json
import tempfile
import zipfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('releases', Path(__file__).resolve().parents[1] / 'releases.py')
releases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(releases)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.registry = {'schema': 2, 'repository': 'owner/repo', 'current': 'v2.8-v0.8', 'releases': [{'id': 'v2.8-v0.8', 'tag': 'release-v2.8-v0.8', 'firmware': '2.8', 'companion': '0.8', 'summary': 'Example'}]}
        self.record = self.registry['releases'][0]

    def test_registry_rejects_duplicates_and_archive_branches(self):
        releases.validate_registry(self.registry)
        for change in ('duplicate', 'branch', 'tag', 'path'):
            registry = copy.deepcopy(self.registry)
            if change == 'duplicate':
                registry['releases'].append(copy.deepcopy(self.record))
            elif change == 'path':
                registry['releases'][0]['firmware'] = '../../private'
            elif change == 'branch':
                registry['releases'][0]['branch'] = 'archive/old'
            else:
                registry['releases'][0]['tag'] = 'wrong'
            with self.assertRaises(ValueError):
                releases.validate_registry(registry)

    def test_packaging_refresh_preserves_original_tag_reference(self):
        self.record['previous_tag'] = self.record['tag']
        self.record['tag'] += '-source-r2'
        releases.validate_registry(self.registry)
        self.record['previous_tag'] = 'unrelated'
        with self.assertRaises(ValueError):
            releases.validate_registry(self.registry)

    def test_source_validation_rejects_extra_old_versions_and_runtime_records(self):
        files = 'Pico/v2.8/firmware/code.py\nPC/v0.8/run.sh'
        with patch.object(releases, 'git', side_effect=['commit', files]):
            releases.verify_source_tree(self.record)
        for extra in ('\nPico/v2.7/firmware/code.py', '\nprivate/key.txt', '\nPC/v0.8/.venv/file', '\nPico/v2.8/vault-a.json'):
            with patch.object(releases, 'git', side_effect=['commit', files + extra]):
                with self.assertRaises(ValueError):
                    releases.verify_source_tree(self.record)

    def test_notes_use_source_downloads_and_no_archive_branches(self):
        title, notes = releases.release_notes(self.registry, self.record)
        self.assertIn('Source code (zip)', notes)
        self.assertNotIn('/tree/archive/', notes)
        self.assertIn('/blob/release-v2.8-v0.8/Pico/v2.8/README.md', notes)

    def test_publication_refuses_dirty_checkout_before_remote_action(self):
        with patch.object(releases, 'git', return_value=' M code.py') as git, patch.object(releases, 'run') as run:
            with self.assertRaises(ValueError):
                releases.publish(self.registry, [self.record], Path('/unused'))
            git.assert_called_once_with('status', '--porcelain')
            run.assert_not_called()

    def test_publication_pushes_main_and_tags_without_archive_branches(self):
        calls = []
        def git(*args):
            calls.append(args)
            if args == ('status', '--porcelain'):
                return ''
            if args == ('branch', '--show-current'):
                return 'main'
            if args[0] == 'rev-parse':
                return 'same-commit'
            if args == ('remote', 'get-url', 'origin'):
                return 'https://github.com/owner/repo.git'
            return ''
        with patch.object(releases, 'git', side_effect=git), patch.object(releases, 'build_downloads', return_value=[]), patch.object(releases, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = '{"assets":[]}'
            releases.publish(self.registry, [self.record], Path('/unused'))
        push = next(args for args in calls if args[0] == 'push')
        self.assertEqual(push, ('push', '--atomic', 'origin', 'refs/heads/main', 'refs/tags/release-v2.8-v0.8'))

    def archive_files(self, record, component):
        if component == 'firmware':
            prefix = 'Pico/v' + record['firmware']
            names = {'firmware/code.py': b'pass\n', 'firmware/lib/driver.mpy': b'library', 'update.sh': b'exit 0\n', 'tests/test_example.py': b'test', 'baseline/old.py': b'old', 'docs/changes-from-old.json': b'{}'}
        else:
            prefix = 'PC/v' + record['companion']
            names = {'vault_companion/ui.py': b'application', 'run.sh': b'exit 0\n', 'update.sh': b'old-path', 'firefox/native_host.py': b'helper', 'tests/test_example.py': b'test'}
        result = []
        for name, data in names.items():
            info = zipfile.ZipInfo(prefix + '/' + name, (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            result.append((info, data))
        return result

    def test_separate_downloads_preserve_libraries_and_omit_history(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(releases, 'component_archive', side_effect=self.archive_files):
            files = releases.build_downloads(self.record, Path(temp))
            self.assertEqual([p.name for p in files], ['Firmware-v2.8.zip', 'Companion-v0.8.zip'])
            with zipfile.ZipFile(files[0]) as archive:
                names = archive.namelist()
                self.assertEqual(archive.read('Bit-warden-analog/Pico/v2.8/firmware/lib/driver.mpy'), b'library')
                self.assertFalse(any('/PC/' in name or '/tests/' in name or '/baseline/' in name for name in names))
                self.assertIn('Bit-warden-analog/FIRMWARE-START-HERE.md', names)
                self.assertTrue(archive.getinfo('Bit-warden-analog/Pico/v2.8/update.sh').external_attr >> 16 & 0o111)

    def test_companion_download_matches_bundled_firmware_patch(self):
        record = dict(self.record, firmware='2.7.2', companion='0.7')
        with tempfile.TemporaryDirectory() as temp, patch.object(releases, 'component_archive', side_effect=self.archive_files):
            files = releases.build_downloads(record, Path(temp))
            with zipfile.ZipFile(files[1]) as archive:
                self.assertIn(b'../../Pico/v2.7.2/update.sh', archive.read('Bit-warden-analog/PC/v0.7/update.sh'))
                self.assertEqual(archive.read('Bit-warden-analog/PC/v0.7/vault_companion/ui.py'), b'application')
                self.assertTrue(archive.getinfo('Bit-warden-analog/PC/v0.7/run.sh').external_attr >> 16 & 0o111)

    def test_prototype_has_firmware_only_and_explicit_install_limit(self):
        record = dict(self.record, firmware='1', companion=None)
        with tempfile.TemporaryDirectory() as temp, patch.object(releases, 'component_archive', side_effect=self.archive_files):
            files = releases.build_downloads(record, Path(temp))
            self.assertEqual(len(files), 1)
            with zipfile.ZipFile(files[0]) as archive:
                self.assertIn(b'No safe automatic installer', archive.read('Bit-warden-analog/FIRMWARE-START-HERE.md'))
        _, notes = releases.release_notes(self.registry, record)
        self.assertIn('No companion existed', notes)

    def test_changed_release_source_is_rejected_before_upload(self):
        def git(*args):
            if args == ('status', '--porcelain'):
                return ''
            if args == ('branch', '--show-current'):
                return 'main'
            if args[0] == 'diff':
                return 'Pico/v2.8/firmware/code.py'
            return ''
        with patch.object(releases, 'git', side_effect=git), patch.object(releases, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'differs from the release tag'):
                releases.publish(self.registry, [self.record], Path('/unused'))
            run.assert_not_called()

    def test_registry_covers_every_original_numbered_version(self):
        root = Path(__file__).resolve().parents[2]
        registry = json.loads((root / '.github/releases.json').read_text())
        records = releases.validate_registry(registry)
        self.assertGreaterEqual(len(records), 19)
        self.assertTrue({'1', '1.1', '2', '2.01', '2.02', '2.1', '2.2', '2.3', '2.4', '2.5', '2.5.1', '2.6', '2.7', '2.7.1', '2.7.2', '2.8'}.issubset({r['firmware'] for r in records}))
        self.assertTrue({'0.1', '0.2', '0.3', '0.3.1', '0.4', '0.4.1', '0.4.2', '0.5', '0.6', '0.7', '0.8'}.issubset({r['companion'] for r in records if r['companion']}))


if __name__ == '__main__':
    unittest.main()
