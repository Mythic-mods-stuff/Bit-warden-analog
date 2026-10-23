from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from vault_companion.ui import CompanionApplication, GLib, Gtk, MainWindow
    GTK_READY = Gtk.init_check()
except (ImportError, ValueError):
    GTK_READY = False


@unittest.skipUnless(GTK_READY, 'GTK 4/display unavailable')
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = CompanionApplication(demo=True)
        cls.application.register(None)

    @classmethod
    def tearDownClass(cls):
        cls.application.quit()

    def setUp(self):
        self.window = None

    def tearDown(self):
        if self.window is not None:
            self.window.on_close()
            self.window.destroy()

    def test_demo_opens_no_serial_connection_and_updates_simulated_label(self):
        with patch('vault_companion.ui.Connection', side_effect=AssertionError('must not connect')):
            self.window = MainWindow(self.application, demo=True)
            self.assertEqual(self.window.fields['vault'].get_text(), 'Locked')
            self.window.toggle_connection()
            self.assertEqual(self.window.fields['vault'].get_text(), 'Unlocked')
            self.assertIsNone(self.window.connection)

    def test_empty_discovery_disables_connect(self):
        with patch('vault_companion.ui.discover', return_value=[]):
            self.window = MainWindow(self.application)
            self.assertFalse(self.window.connect_button.get_sensitive())
            self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')

    def test_waiting_replaces_stale_unlocked_status(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.window.receive(0, {'kind': 'waiting', 'message': 'Waiting for the Pico.'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')
        self.assertEqual(self.window.fields['checked'].get_text(), 'Waiting for reply')

    def test_events_from_old_connections_are_ignored(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.generation = 2
        self.window.receive(1, {'kind': 'status', 'vault': 'unlocked'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Locked')

    def test_closed_connection_clears_firmware_and_status(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.3', 'mode': 'normal'})
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        with patch('vault_companion.ui.discover', return_value=[]):
            self.window.receive(0, {'kind': 'closed'})
        self.assertEqual(self.window.fields['vault'].get_text(), 'Unknown')
        self.assertEqual(self.window.fields['firmware'].get_text(), '—')

    def test_worker_updates_widgets_through_main_loop(self):
        from test_protocol import Bridge
        from vault_companion.device import Connection, Device
        bridge = Bridge()
        bridge.unlocked = True
        devices = [Device('/dev/fake', 'TEST', 'Pico')]
        def connect(device, emit):
            return Connection(device, emit, opener=lambda path: bridge)
        worker = None
        with patch('vault_companion.ui.discover', return_value=devices), \
             patch('vault_companion.ui.Connection', side_effect=connect):
            self.window = MainWindow(self.application)
            self.window.toggle_connection()
            worker = self.window.connection
            try:
                deadline = time.monotonic() + 2
                context = GLib.MainContext.default()
                while time.monotonic() < deadline and self.window.fields['vault'].get_text() != 'Unlocked':
                    while context.pending():
                        context.iteration(False)
                    time.sleep(.002)
                self.assertEqual(self.window.fields['vault'].get_text(), 'Unlocked')
                self.assertEqual(self.window.fields['firmware'].get_text(), '2.3')
            finally:
                self.window.disconnect()
                worker.thread.join(1)
            self.assertTrue(bridge.closed)


    def test_password_masked_and_save_requires_pairing_and_unlock(self):
        self.window = MainWindow(self.application, demo=True)
        self.assertFalse(self.window.entry_fields['password'].get_visibility())
        self.assertFalse(self.window.save_button.get_sensitive())
        self.window.demo = False
        self.window.connection = type('Fake', (), {'close': lambda self: None})()
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.3', 'paired': True})
        self.assertFalse(self.window.save_button.get_sensitive())
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.assertTrue(self.window.save_button.get_sensitive())

    def test_success_clears_password_but_keeps_account_and_username(self):
        self.window = MainWindow(self.application, demo=True)
        for key, field in self.window.entry_fields.items():
            field.set_text({'site': 'Demo', 'username': 'testuser', 'password': 'Test123!'}[key])
        self.window.reveal.set_active(True)
        self.window.receive(0, {'kind': 'result', 'operation': 'save', 'state': 'saved'})
        self.assertEqual(self.window.entry_fields['password'].get_text(), '')
        self.assertEqual(self.window.entry_fields['username'].get_text(), 'testuser')
        self.assertFalse(self.window.entry_fields['password'].get_visibility())

    def test_submission_once_and_uncertain_save_requires_manual_action(self):
        self.window = MainWindow(self.application, demo=True)
        from unittest.mock import Mock
        fake = Mock()
        fake.submit.return_value = True
        self.window.connection = fake
        self.window.demo = False
        self.window.paired = self.window.unlocked = True
        self.window.entry_fields['site'].set_text('Demo')
        self.window.entry_fields['password'].set_text('Test123!')
        self.window.send_entry()
        self.window.send_entry()
        self.assertEqual(fake.submit.call_count, 1)
        self.window.receive(0, {'kind': 'operation_error', 'message': 'Save outcome unknown.'})
        self.assertEqual(fake.submit.call_count, 1)
        self.assertFalse(self.window.busy)

    def test_closed_during_save_warns_and_clears_secret(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.busy = True
        self.window.current_operation = 'save'
        self.window.entry_fields['password'].set_text('Test123!')
        with patch('vault_companion.ui.discover', return_value=[]):
            self.window.receive(0, {'kind': 'closed'})
        self.assertIn('may have completed', self.window.operation_message.get_text())
        self.assertEqual(self.window.entry_fields['password'].get_text(), '')


    def test_update_mode_sends_only_explicitly_checked_fields(self):
        from unittest.mock import Mock
        self.window = MainWindow(self.application, demo=True)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.connection.submit.return_value = True
        self.window.paired = self.window.unlocked = True
        self.window.mode.set_selected(1)
        self.window.update_controls()
        self.assertFalse(self.window.entry_fields['site'].get_sensitive())
        self.assertFalse(self.window.entry_fields['username'].get_sensitive())
        self.assertFalse(self.window.entry_fields['password'].get_sensitive())
        self.window.send_entry()
        self.window.connection.submit.assert_not_called()
        self.window.entry_fields['password'].set_text('NotSelected123!')
        self.window.change_username.set_active(True)
        self.window.entry_fields['username'].set_text('')
        self.window.send_entry()
        self.window.connection.submit.assert_called_once_with('update', {'username': ''})

    def test_empty_replacement_password_is_rejected_before_submission(self):
        from unittest.mock import Mock
        self.window = MainWindow(self.application, demo=True)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.paired = self.window.unlocked = True
        self.window.mode.set_selected(1)
        self.window.change_password.set_active(True)
        self.window.send_entry()
        self.window.connection.submit.assert_not_called()
        self.assertIn('cannot be empty', self.window.operation_message.get_text())

    def test_demo_generator_masks_value_and_selects_password_change_without_usb(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.mode.set_selected(1)
        for name, option in self.window.generator_groups.items():
            option.set_active(name == 'digits')
        self.window.generator_length.set_value(12)
        self.window.generate_password()
        self.assertEqual(len(self.window.entry_fields['password'].get_text()), 12)
        self.assertTrue(self.window.entry_fields['password'].get_text().isdigit())
        self.assertFalse(self.window.entry_fields['password'].get_visibility())
        self.assertTrue(self.window.change_password.get_active())
        self.assertIsNone(self.window.connection)

    def test_failed_generation_keeps_existing_password(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.entry_fields['password'].set_text('Kept123!')
        self.window.generator_length.set_value(1)
        self.window.generate_password()
        self.assertEqual(self.window.entry_fields['password'].get_text(), 'Kept123!')

    def test_check_warning_survives_status_reconnect_and_blocks_until_ack(self):
        from unittest.mock import Mock
        self.window = MainWindow(self.application, demo=True)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.paired = self.window.unlocked = True
        self.window.receive(0, {'kind': 'operation_error', 'message': 'Unknown outcome.', 'uncertain': True})
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.3', 'paired': True})
        self.assertTrue(self.window.check_notice.get_visible())
        self.assertFalse(self.window.save_button.get_sensitive())
        self.window.entry_fields['site'].set_text('Example')
        self.window.entry_fields['password'].set_text('Test123!')
        self.window.send_entry()
        self.window.connection.submit.assert_not_called()
        self.window.receive(0, {'kind': 'acknowledged'})
        self.assertFalse(self.window.check_notice.get_visible())
        self.assertTrue(self.window.save_button.get_sensitive())

    def test_pending_marker_from_previous_app_run_restores_warning(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.3', 'paired': True, 'check_required': True})
        self.assertTrue(self.window.check_notice.get_visible())

    def test_progress_reports_saving_then_verified(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'operation', 'stage': 'saving', 'message': 'Saving and verifying…'})
        self.assertIn('Saving', self.window.operation_message.get_text())
        self.window.receive(0, {'kind': 'result', 'operation': 'update', 'state': 'saved'})
        self.assertIn('Verified', self.window.operation_message.get_text())


if __name__ == '__main__':
    unittest.main()
