import unittest
from unittest.mock import Mock, patch
import test_ui
from vault_companion.device import Device


@unittest.skipUnless(test_ui.GTK_READY, 'GTK/display unavailable')
class ModernWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = test_ui.CompanionApplication(demo=True)
        cls.application.set_application_id('org.picovault.Companion.TestsV09')
        cls.application.register(None)

    tearDownClass = classmethod(test_ui.WindowTests.tearDownClass.__func__)
    setUp = test_ui.WindowTests.setUp
    tearDown = test_ui.WindowTests.tearDown
    browser_window = test_ui.WindowTests.browser_window

    def test_wait_shift_tab_and_profiles_are_editable(self):
        window = self.browser_window()
        window.modern = True
        window.sequence_entry.set_text('username')
        window.sequence_step.set_selected(5)
        window.wait_seconds.set_value(2)
        window.append_sequence_step()
        window.sequence_step.set_selected(4)
        window.append_sequence_step()
        window.profile_layout.set_selected(2)
        window.override_delay.set_active(True)
        window.profile_delay.set_value(3)
        value = window.entry_options()
        self.assertEqual(value['sequence'], ['username', {'wait': 2}, 'shift_tab'])
        self.assertEqual(value['typing_layout'], 'DE')
        self.assertEqual(value['typing_delay'], 3)
        window.sequence_entry.set_text('password, wait:2:invalid')
        with self.assertRaises(ValueError):
            window.entry_options()

    def test_reconnect_only_same_serial_without_replaying_actions(self):
        window = self.browser_window()
        window.connection = None
        window.reconnect_serial = 'MINE'
        window.reconnect_allowed = window.reconnect_armed = True
        devices = [Device('/dev/other', 'OTHER', 'Pico'), Device('/dev/new', 'MINE', 'Pico')]
        with patch('vault_companion.ui.discover', return_value=devices), patch('vault_companion.ui.Connection') as connection:
            window.refresh_tick()
            self.assertEqual(connection.call_args.args[0].serial_number, 'MINE')
            connection.return_value.start.assert_called_once()
            connection.return_value.submit.assert_not_called()

    def test_reconnect_ignores_other_devices_and_limits_attempts(self):
        window = self.browser_window()
        window.connection = None
        window.reconnect_serial = 'MINE'
        window.reconnect_armed = True
        with patch('vault_companion.ui.discover', return_value=[Device('/dev/other', 'OTHER', 'Pico')]), patch('vault_companion.ui.Connection') as connection:
            window.refresh_tick()
            connection.assert_not_called()
        window.reconnect_attempts = 5
        with patch('vault_companion.ui.discover', return_value=[Device('/dev/new', 'MINE', 'Pico')]), patch('vault_companion.ui.Connection') as connection:
            window.refresh_tick()
            connection.assert_not_called()

    def test_manual_disconnect_disarms_reconnection(self):
        window = self.browser_window()
        window.reconnect_allowed = window.reconnect_armed = True
        window.reconnect_serial = 'MINE'
        with patch('vault_companion.ui.discover', return_value=[]):
            window.disconnect()
        self.assertFalse(window.reconnect_armed)
        self.assertFalse(window.reconnect_allowed)
        self.assertIsNone(window.reconnect_serial)

    def test_restore_available_when_paired_locked_and_clears_drafts(self):
        window = self.browser_window()
        window.modern = True
        window.unlocked = False
        window.update_controls()
        self.assertTrue(window.restore_button.get_sensitive())
        self.assertFalse(window.backup_button.get_sensitive())
        window.entry_fields['password'].set_text('dummy-draft')
        file = Mock()
        file.get_path.return_value = '/tmp/dummy-backup.json'
        dialog = Mock()
        dialog.get_file.return_value = file
        window.backup_selected(dialog, test_ui.Gtk.ResponseType.ACCEPT, True, window.generation)
        window.connection.submit.assert_called_once_with('restore', {'path': '/tmp/dummy-backup.json'})
        self.assertEqual(window.entry_fields['password'].get_text(), '')
        self.assertEqual(window.credentials, [])

    def test_updater_requires_dry_run_and_mount_change_invalidates_it(self):
        window = self.browser_window()
        window.install_firmware()
        self.assertIsNone(window.update_job)
        self.assertFalse(window.install_button.get_sensitive())
        job = Mock()
        window.update_finished(job, 'dry run verified', False, None)
        self.assertTrue(window.install_button.get_sensitive())
        window.update_target.set_text('/a/different/CIRCUITPY')
        self.assertFalse(window.install_button.get_sensitive())
        self.assertIsNone(window.update_job)
        job.close.assert_called_once()

    def test_uncertain_restore_shows_check_required(self):
        window = self.browser_window()
        window.busy = True
        window.receive(window.generation, {'kind': 'transfer_done', 'operation': 'restore', 'state': 'uncertain'})
        self.assertTrue(window.check_required)
        self.assertTrue(window.ack_button.get_visible())
