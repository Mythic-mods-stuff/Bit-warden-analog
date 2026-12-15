"""v2.01 regression tests. Temporary files and mocked hardware only."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))
from vault_app.app import App
from vault_app.maintenance import MaintenanceConfig, maintenance_lines


class Hardware:
    def __init__(self):
        self.encoder = types.SimpleNamespace(position=0)
        self.button = types.SimpleNamespace(value=True)
        self.mounts = []
        self.keyboard_calls = 0
        self.lines = []
        self.display = types.SimpleNamespace(show=self.lines.append)
        self.fail_mount = False

    def usb_connected(self):
        return True

    def connect_sd(self, readonly=False):
        self.mounts.append(readonly)
        if self.fail_mount:
            raise OSError("injected failure; must not be displayed")

    def connect_keyboard(self):
        self.keyboard_calls += 1
        raise AssertionError("Must not send anything")


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name)/'vault-maintenance.json'
        self.config = MaintenanceConfig(str(self.path))
        self.hw = Hardware()
        self.reset = types.SimpleNamespace(pending=lambda: False)

    def tearDown(self):
        self.temporary.cleanup()

    def app(self):
        app = App(self.hw)
        app.maintenance = self.config
        return app

    def test_default_off_keeps_sd_unmounted(self):
        self.assertFalse(self.config.enabled())
        lines = maintenance_lines(self.hw, self.config, self.reset)
        self.assertEqual(self.hw.mounts, [])
        self.assertEqual(lines[2], 'SD access: Off')

    def test_on_persists_and_grants_host_exclusive_write_ownership(self):
        self.config.save(True)
        reloaded = MaintenanceConfig(str(self.path))
        self.assertTrue(reloaded.enabled())
        lines = maintenance_lines(self.hw, reloaded, self.reset)
        self.assertEqual(self.hw.mounts, [True])
        self.assertEqual(lines[2], 'SD files: ready')
        self.assertEqual(self.hw.keyboard_calls, 0)

    def test_disable_replaces_preference(self):
        self.config.save(True)
        self.config.save(False)
        self.assertFalse(MaintenanceConfig(str(self.path)).enabled())
        self.assertFalse(Path(str(self.path)+'.tmp').exists())

    def test_invalid_or_partial_config_defaults_off(self):
        for value in ('', '{', 'true', '[]', '{"sd_access": 1}', '{"sd_access": "true"}',
                      '{"sd_access": true, "unknown": 1}', ' ' * 129):
            self.path.write_text(value)
            lines = maintenance_lines(self.hw, self.config, self.reset)
            self.assertEqual(lines[2], 'SD access: Off')
        self.assertEqual(self.hw.mounts, [])

    def test_uncommitted_temporary_enable_is_ignored(self):
        Path(str(self.path)+'.tmp').write_text('{"sd_access": true}')
        self.assertFalse(self.config.enabled())

    def test_failed_save_does_not_report_success(self):
        app = self.app()
        app.unlocked = True
        with patch('vault_app.maintenance.os.rename', side_effect=OSError('failure')):
            app.action('maintenance_sd')
        self.assertEqual(app.notice_lines[0], 'Setting not saved')
        self.assertFalse(self.config.enabled())
        self.assertTrue(app.unlocked)

    def test_toggle_requires_unlock_and_does_not_mount_sd(self):
        app = self.app()
        app.action('maintenance_sd')
        self.assertFalse(self.path.exists())
        self.assertEqual(app.state, 'locked')
        app.unlocked = True
        app.action('maintenance_sd')
        self.assertTrue(self.config.enabled())
        self.assertEqual(app.notice_lines[0], 'SD access: On')
        self.assertEqual(self.hw.mounts, [])
        app.action('maintenance_sd')
        self.assertFalse(self.config.enabled())

    def test_settings_shows_actual_flag(self):
        app = self.app()
        app.unlocked = True
        app.route('settings')
        self.assertIn(('SD in maint.: Off', 'maintenance_sd'), app.screen.items)
        self.config.save(True)
        app.route('settings')
        self.assertIn(('SD in maint.: On', 'maintenance_sd'), app.screen.items)

    def test_reset_pending_blocks_export_even_when_enabled(self):
        self.config.save(True)
        lines = maintenance_lines(self.hw, self.config, types.SimpleNamespace(pending=lambda: True))
        self.assertEqual(lines[2], 'SD: reset pending')
        self.assertEqual(self.hw.mounts, [])

    def test_missing_sd_preserves_pico_access_and_does_not_show_exception(self):
        self.config.save(True)
        self.hw.fail_mount = True
        lines = maintenance_lines(self.hw, self.config, self.reset)
        self.assertEqual(lines[1], 'Pico files: ready')
        self.assertEqual(lines[2], 'SD: check card')
        self.assertNotIn('injected', ' '.join(lines))

    def test_all_maintenance_lines_fit_twenty_columns(self):
        for enabled in (False, True):
            self.config.save(enabled)
            for fail in (False, True):
                self.hw.fail_mount = fail
                lines = maintenance_lines(self.hw, self.config, self.reset)
                self.assertEqual(len(lines), 4)
                self.assertTrue(all(len(line) <= 20 for line in lines))

    def test_entrypoint_in_maintenance_never_starts_app(self):
        class EndLoop(Exception):
            pass
        module = types.ModuleType('vault_app.board_config')
        module.Hardware = lambda: self.hw
        modules = {'vault_app.board_config': module, 'usb_cdc': types.SimpleNamespace(console=object())}
        for enabled in (False, True):
            self.config.save(enabled)
            def lines(hw):
                return maintenance_lines(hw, self.config, self.reset)
            with patch.dict(sys.modules, modules), patch('vault_app.maintenance.maintenance_lines', side_effect=lines), \
                 patch('vault_app.app.App', side_effect=AssertionError('Vault must stay closed')), \
                 patch('time.sleep', side_effect=EndLoop):
                with self.assertRaises(EndLoop):
                    runpy.run_path(str(Path(__file__).resolve().parents[1]/'firmware/code.py'))

    def test_hardware_mount_mode_does_not_change_normal_write_ownership(self):
        import importlib.util
        path = Path(__file__).resolve().parents[1]/'firmware/vault_app/board_config.py'
        mounts = []
        modules = {name: types.ModuleType(name) for name in ('board', 'busio', 'digitalio', 'rotaryio', 'supervisor')}
        modules['sdcardio'] = types.ModuleType('sdcardio')
        modules['storage'] = types.SimpleNamespace(VfsFat=lambda sd: sd,
            mount=lambda vfs, path, **kwargs: mounts.append((path, kwargs)))
        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location('board_mount_test', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            hw = module.Hardware.__new__(module.Hardware)
            hw.sd = object()
            hw.mounted = False
            hw.connect_sd()
            hw.mounted = False
            hw.connect_sd(readonly=True)
        self.assertEqual(mounts, [('/sd', {'readonly': False}), ('/sd', {'readonly': True})])

    def test_empty_username_and_password_messages_send_nothing(self):
        app = self.app()
        app.unlocked = True
        app.entry_index = 0
        for mode in ('username', 'both'):
            app.entries = [{'site': 'Dummy', 'username': '', 'password': 'Test123'}]
            app.typing_mode = mode
            app.start_typing()
            self.assertEqual(app.notice_lines[0], 'No username saved')
        app.entries = [{'site': 'Dummy', 'username': 'testuser', 'password': ''}]
        app.typing_mode = 'password'
        app.start_typing()
        self.assertEqual(app.notice_lines[0], 'No password saved')
        self.assertEqual(self.hw.keyboard_calls, 0)

    def test_unsupported_symbol_message_does_not_expose_the_secret(self):
        app = self.app()
        app.entries = [{'site': 'Dummy', 'username': 'testuser', 'password': 'secret💥'}]
        app.entry_index = 0
        app.typing_mode = 'password'
        app.start_typing()
        self.assertEqual(app.notice_lines[0], 'Unsupported symbol')
        self.assertEqual(app.notice_lines[1], 'Layout: US')
        self.assertNotIn('secret', ' '.join(app.notice_lines))
        self.assertNotIn('💥', ' '.join(app.notice_lines))
        self.assertEqual(self.hw.keyboard_calls, 0)


if __name__ == '__main__':
    unittest.main()
