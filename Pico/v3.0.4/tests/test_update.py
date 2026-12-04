"""Updater checks use temporary directories and mocked device discovery only."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1]/'update.sh'
SOURCE = SCRIPT.read_text().split("<<'PY'\n", 1)[1].rsplit('\nPY\n', 1)[0]
UPDATER = {'__name__': 'updater_test'}
exec(compile(SOURCE, str(SCRIPT), 'exec'), UPDATER)


class UpdaterTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.release = self.root/'release'
        self.firmware = self.release/'firmware'
        self.target = self.root/'CIRCUITPY'
        self.firmware.mkdir(parents=True)
        self.target.mkdir()
        for name in ('boot.py', 'code.py', 'vault_app/app.py', 'lib/keyboard.mpy'):
            for root in (self.firmware, self.target):
                file = root/name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(('dummy '+name).encode())

    def tearDown(self):
        self.temporary.cleanup()

    def test_unchanged_files_are_not_planned_or_rewritten(self):
        before = (self.target/'code.py').stat().st_mtime_ns
        self.assertEqual(UPDATER['build_plan'](self.firmware, self.target), [])
        self.assertEqual((self.target/'code.py').stat().st_mtime_ns, before)

    def test_only_changed_and_new_files_are_in_plan_with_entrypoint_last(self):
        (self.firmware/'code.py').write_text('new entrypoint')
        (self.firmware/'vault_app/new.py').write_text('new module')
        (self.firmware/'boot.py').write_text('new boot')
        planned = UPDATER['build_plan'](self.firmware, self.target)
        self.assertEqual([str(p[0].relative_to(self.firmware)) for p in planned],
                         ['vault_app/new.py', 'boot.py', 'code.py'])

    def test_data_preferences_and_docs_are_never_in_payload(self):
        for name in ('vault_data.json', 'vault-maintenance.json', 'settings.toml', 'README.md', 'sd/secret.json'):
            file = self.firmware/name
            file.parent.mkdir(exist_ok=True)
            file.write_text('must not copy')
        self.assertEqual(UPDATER['build_plan'](self.firmware, self.target), [])

    def test_symlink_destination_is_rejected(self):
        destination = self.target/'vault_app/app.py'
        destination.unlink()
        destination.symlink_to(self.root/'unrelated')
        with self.assertRaises(RuntimeError):
            UPDATER['build_plan'](self.firmware, self.target)

    def test_install_verifies_copy_and_does_not_touch_other_files(self):
        original = (self.target/'lib/keyboard.mpy').read_bytes()
        (self.firmware/'vault_app/app.py').write_text('updated')
        for source, destination, expected in UPDATER['build_plan'](self.firmware, self.target):
            UPDATER['install_file'](source, destination, expected)
        self.assertEqual((self.target/'vault_app/app.py').read_text(), 'updated')
        self.assertEqual((self.target/'lib/keyboard.mpy').read_bytes(), original)
        self.assertEqual(list(self.target.rglob('.vault-update-*')), [])

    def test_failed_copy_keeps_original_and_cleans_own_temporary_file(self):
        source = self.firmware/'code.py'
        destination = self.target/'code.py'
        old = destination.read_bytes()
        with self.assertRaises(RuntimeError):
            UPDATER['install_file'](source, destination, 'wrong hash')
        self.assertEqual(destination.read_bytes(), old)
        self.assertEqual(list(self.target.glob('.vault-update-*')), [])

    def test_non_mount_and_readonly_mount_are_rejected(self):
        import json
        for mounts in ([], [{'target': str(self.target), 'source': '/dev/test', 'options': 'ro'}]):
            with patch.dict(UPDATER, {'command': lambda *args: json.dumps({'filesystems': mounts})}):
                with self.assertRaises(RuntimeError):
                    UPDATER['verify_target'](self.target, self.firmware)

    def test_sd_volume_is_rejected_even_if_pico_usb_identity_matches(self):
        import json
        mount = {'target': str(self.target), 'source': '/dev/test', 'options': 'rw'}
        props = {'ID_FS_LABEL': 'SDCARD', 'ID_USB_VENDOR_ID': '239a', 'ID_USB_SERIAL_SHORT': 'TEST'}
        with patch.dict(UPDATER, {'command': lambda *args: json.dumps({'filesystems': [mount]}),
                                  'properties': lambda device: props}):
            with self.assertRaises(RuntimeError):
                UPDATER['verify_target'](self.target, self.firmware)

    def test_dry_run_does_not_install_or_sync(self):
        (self.firmware/'code.py').write_text('changed')
        with patch.dict(UPDATER, {'verify_target': lambda *args: ('/dev/test', 'TEST'),
                                  'install_file': lambda *args: self.fail('dry run wrote a file')}), \
             patch('os.sync', side_effect=AssertionError('dry run synced')):
            UPDATER['main'](self.release, ['--target', str(self.target), '--dry-run'])
        self.assertNotEqual((self.target/'code.py').read_text(), 'changed')

    def test_device_change_stops_before_writing(self):
        (self.firmware/'code.py').write_text('changed')
        with patch.dict(UPDATER, {'verify_target': unittest.mock.Mock(side_effect=[('/dev/test','A'),('/dev/test','B')]),
                                  'install_file': lambda *args: self.fail('wrote to replacement device')}):
            with self.assertRaises(RuntimeError):
                UPDATER['main'](self.release, ['--target', str(self.target)])


if __name__ == '__main__':
    unittest.main()
