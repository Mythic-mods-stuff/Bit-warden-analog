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
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.5', 'mode': 'normal'})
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
                self.assertEqual(self.window.fields['firmware'].get_text(), '2.5')
            finally:
                self.window.disconnect()
                worker.thread.join(1)
            self.assertTrue(bridge.closed)


    def test_password_masked_and_save_requires_pairing_and_unlock(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.mode.set_selected(0)
        self.assertFalse(self.window.entry_fields['password'].get_visibility())
        self.assertFalse(self.window.save_button.get_sensitive())
        self.window.demo = False
        self.window.connection = type('Fake', (), {'close': lambda self: None})()
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.5', 'paired': True})
        self.assertFalse(self.window.save_button.get_sensitive())
        self.window.entry_fields['site'].set_text('Demo')
        self.window.entry_fields['password'].set_text('Test123!')
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.assertTrue(self.window.save_button.get_sensitive())

    def test_success_clears_password_but_keeps_account_and_username(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.mode.set_selected(0)
        for key, field in self.window.entry_fields.items():
            field.set_text({'site': 'Demo', 'username': 'testuser', 'password': 'Test123!'}[key])
        self.window.reveal.set_active(True)
        self.window.receive(0, {'kind': 'result', 'operation': 'save', 'state': 'saved'})
        self.assertEqual(self.window.entry_fields['password'].get_text(), '')
        self.assertEqual(self.window.entry_fields['username'].get_text(), 'testuser')
        self.assertFalse(self.window.entry_fields['password'].get_visibility())

    def test_submission_once_and_uncertain_save_requires_manual_action(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.mode.set_selected(0)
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
        self.window.credentials = [{'catalog': 'aa'*16, 'target': 'bb'*16, 'site': 'Example', 'username': 'testuser'}]
        self.window.render_catalog()
        self.window.entry_list.select_row(self.window.entry_list.get_first_child())
        self.window.mode.set_selected(1)
        self.window.edit_selector.set_selected(1)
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
        self.window.connection.submit.assert_called_once_with('manage_update', {'catalog': 'aa'*16, 'target': 'bb'*16, 'changes': {'username': ''}})

    def test_empty_replacement_password_is_rejected_before_submission(self):
        from unittest.mock import Mock
        self.window = MainWindow(self.application, demo=True)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.paired = self.window.unlocked = True
        self.window.credentials = [{'catalog': 'aa'*16, 'target': 'bb'*16, 'site': 'Example', 'username': 'testuser'}]
        self.window.render_catalog()
        self.window.entry_list.select_row(self.window.entry_list.get_first_child())
        self.window.mode.set_selected(1)
        self.window.edit_selector.set_selected(1)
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
        self.window.mode.set_selected(0)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.paired = self.window.unlocked = True
        self.window.receive(0, {'kind': 'operation_error', 'message': 'Unknown outcome.', 'uncertain': True})
        self.window.receive(0, {'kind': 'status', 'vault': 'unlocked'})
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.5', 'paired': True})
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
        self.window.receive(0, {'kind': 'connected', 'firmware': '2.5', 'paired': True, 'check_required': True})
        self.assertTrue(self.window.check_notice.get_visible())

    def test_progress_reports_saving_then_verified(self):
        self.window = MainWindow(self.application, demo=True)
        self.window.receive(0, {'kind': 'operation', 'stage': 'saving', 'message': 'Saving and verifying…'})
        self.assertIn('Saving', self.window.operation_message.get_text())
        self.window.receive(0, {'kind': 'result', 'operation': 'update', 'state': 'saved'})
        self.assertIn('Verified', self.window.operation_message.get_text())


    def browser_window(self):
        from unittest.mock import Mock
        self.window = MainWindow(self.application, demo=True)
        self.window.demo = False
        self.window.connection = Mock()
        self.window.connection.submit.return_value = True
        self.window.paired = self.window.unlocked = True
        self.window.receive(0, {'kind': 'catalog', 'entries': [
            {'catalog': 'aa'*16, 'target': 'bb'*16, 'site': 'Mail', 'username': 'alice'},
            {'catalog': 'aa'*16, 'target': 'cc'*16, 'site': 'Mail', 'username': 'bob'}]})
        self.window.entry_list.select_row(self.window.entry_list.get_first_child())
        return self.window

    def test_pages_keep_browser_editor_and_settings_separate(self):
        window = self.browser_window()
        self.assertEqual(window.pages.get_pages().get_n_items(), 3)
        self.assertEqual(window.pages.get_visible_child_name(), 'credentials')
        window.start_edit()
        self.assertEqual(window.pages.get_visible_child_name(), 'editor')
        self.assertIsNone(window.edit_selection)
        window.edit_selector.set_selected(1)
        self.assertEqual(window.edit_selection['username'], 'alice')
        self.assertEqual(window.entry_fields['username'].get_text(), 'alice')
        self.assertEqual(window.entry_fields['password'].get_text(), '')
        self.assertFalse(window.change_username.get_active())
        self.assertFalse(window.change_password.get_active())

    def test_search_distinguishes_same_site_by_username(self):
        window = self.browser_window()
        window.search.set_text('bob')
        window.render_catalog()
        first = window.entry_list.get_first_child()
        self.assertEqual(first.metadata['username'], 'bob')
        self.assertIsNone(first.get_next_sibling())

    def test_delete_request_contains_selected_reference_only(self):
        window = self.browser_window()
        window.delete_selected()
        window.connection.submit.assert_called_once_with('delete', {'catalog': 'aa'*16, 'target': 'bb'*16})
        self.assertTrue(window.busy)
        self.assertIn('Info', window.operation_message.get_text())

    def test_typing_request_carries_delay_mode_and_no_credential_fields(self):
        window = self.browser_window()
        window.typing_mode.set_selected(2)
        window.typing_delay.set_value(9)
        window.type_selected()
        window.connection.submit.assert_called_once_with('type', {'catalog': 'aa'*16, 'target': 'bb'*16, 'mode': 'both', 'delay': 9})

    def test_lock_clears_list_selection_and_password(self):
        window = self.browser_window()
        window.start_edit()
        window.mode.set_selected(0)
        window.search.set_text('alice')
        window.entry_fields['site'].set_text('Mail')
        window.entry_fields['password'].set_text('Unsaved123!')
        window.receive(0, {'kind': 'status', 'vault': 'locked'})
        self.assertEqual(window.credentials, [])
        self.assertIsNone(window.edit_selection)
        self.assertIsNone(window.entry_list.get_first_child())
        self.assertTrue(all(field.get_text() == '' for field in window.entry_fields.values()))
        self.assertEqual(window.search.get_text(), '')
        self.assertFalse(window.type_button.get_sensitive())
        self.assertFalse(window.delete_button.get_sensitive())

    def test_waiting_status_does_not_leave_metadata_visible(self):
        window = self.browser_window()
        window.receive(0, {'kind': 'waiting', 'message': 'Checking the PIN…'})
        self.assertEqual(window.credentials, [])
        self.assertIsNone(window.entry_list.get_first_child())
        self.assertFalse(window.type_button.get_sensitive())

    def test_saved_delay_preferences_survive_new_window(self):
        import tempfile
        from vault_companion.preferences import Preferences
        with tempfile.TemporaryDirectory() as root:
            preferences = Preferences(root)
            self.window = MainWindow(self.application, demo=True, preferences=preferences)
            self.window.typing_delay.set_value(12)
            self.window.save_preferences()
            self.assertEqual(Preferences(root).read(), 12)

    def test_uncertain_actions_block_type_and_delete(self):
        window = self.browser_window()
        window.receive(0, {'kind': 'operation_error', 'message': 'Unconfirmed action.', 'uncertain': True})
        window.type_selected()
        window.delete_selected()
        window.connection.submit.assert_not_called()
        self.assertFalse(window.type_button.get_sensitive())
        self.assertFalse(window.delete_button.get_sensitive())


    def test_sidebar_opens_closes_and_contains_connection_status(self):
        from vault_companion.ui import Gdk
        self.window = MainWindow(self.application, demo=True)
        self.assertFalse(self.window.sidebar.get_reveal_child())
        self.window.sidebar_button.set_active(True)
        self.assertTrue(self.window.sidebar.get_reveal_child())
        for widget in (self.window.banner, self.window.message, self.window.selector, self.window.connect_button, self.window.pair_button, *self.window.fields.values()):
            self.assertTrue(widget.is_ancestor(self.window.sidebar_content))
        self.window.sidebar_close.emit('clicked')
        self.assertFalse(self.window.sidebar.get_reveal_child())
        self.window.sidebar_button.set_active(True)
        self.assertTrue(self.window.sidebar_key(None, Gdk.KEY_Escape, 0, 0))
        self.assertFalse(self.window.sidebar.get_reveal_child())

    def test_cancel_is_hidden_until_cancellable_action_is_pending(self):
        window = self.browser_window()
        self.assertFalse(window.cancel_button.get_visible())
        window.type_selected()
        self.assertTrue(window.cancel_button.get_visible())
        window.receive(0, {'kind': 'result', 'operation': 'type', 'state': 'typed'})
        self.assertFalse(window.cancel_button.get_visible())
        window.busy = True
        window.current_operation = 'ack'
        window.update_controls()
        self.assertFalse(window.cancel_button.get_visible())
        window.current_operation = 'generate'
        window.update_controls()
        self.assertFalse(window.cancel_button.get_visible())

    def test_cancel_request_is_not_repeated_while_waiting_for_result(self):
        window = self.browser_window()
        window.delete_selected()
        window.cancel_operation()
        window.cancel_operation()
        window.connection.cancel.assert_called_once()
        self.assertFalse(window.cancel_button.get_sensitive())
        self.assertTrue(window.cancel_button.get_visible())
        window.receive(0, {'kind': 'result', 'operation': 'delete', 'state': 'cancelled'})
        self.assertFalse(window.cancel_button.get_visible())

    def test_edit_picker_operates_without_credentials_tab_selection(self):
        window = self.browser_window()
        window.entry_list.unselect_all()
        window.pages.set_visible_child_name('editor')
        window.edit_selector.set_selected(2)
        self.assertIsNone(window.selected_entry())
        self.assertEqual(window.edit_selection['username'], 'bob')
        window.change_password.set_active(True)
        window.entry_fields['password'].set_text('Changed123!')
        window.send_entry()
        window.connection.submit.assert_called_once_with('manage_update', {'catalog': 'aa'*16, 'target': 'cc'*16, 'changes': {'password': 'Changed123!'}})

    def test_credentials_selection_never_changes_edit_target(self):
        window = self.browser_window()
        window.edit_selector.set_selected(2)
        window.change_password.set_active(True)
        window.entry_fields['password'].set_text('Draft123!')
        window.entry_list.select_row(window.entry_list.get_first_child())
        self.assertEqual(window.selected_entry()['username'], 'alice')
        self.assertEqual(window.edit_selection['username'], 'bob')
        self.assertEqual(window.entry_fields['password'].get_text(), 'Draft123!')

    def test_search_does_not_replace_edit_selection_or_erase_draft(self):
        window = self.browser_window()
        window.edit_selector.set_selected(2)
        window.change_password.set_active(True)
        window.entry_fields['password'].set_text('Draft123!')
        window.search.set_text('alice')
        window.render_catalog(update_editor=False)
        self.assertEqual(window.edit_selection['username'], 'bob')
        self.assertEqual(window.entry_fields['password'].get_text(), 'Draft123!')
        self.assertEqual(len(window.edit_choices), 2)

    def test_selecting_another_edit_target_clears_secret_and_field_choices(self):
        window = self.browser_window()
        window.edit_selector.set_selected(1)
        window.change_password.set_active(True)
        window.change_username.set_active(True)
        window.entry_fields['password'].set_text('Draft123!')
        window.reveal.set_active(True)
        window.edit_selector.set_selected(2)
        self.assertEqual(window.entry_fields['password'].get_text(), '')
        self.assertEqual(window.entry_fields['username'].get_text(), 'bob')
        self.assertFalse(window.reveal.get_active())
        self.assertFalse(window.change_password.get_active())
        self.assertFalse(window.change_username.get_active())

    def test_refresh_invalidates_old_edit_reference_without_auto_retargeting(self):
        window = self.browser_window()
        window.edit_selector.set_selected(1)
        window.change_password.set_active(True)
        window.entry_fields['password'].set_text('Draft123!')
        window.receive(0, {'kind': 'catalog', 'entries': [{'catalog': 'dd'*16, 'target': 'ee'*16, 'site': 'Mail', 'username': 'alice'}]})
        self.assertIsNone(window.edit_selection)
        self.assertEqual(window.edit_selector.get_selected(), 0)
        self.assertEqual(window.entry_fields['password'].get_text(), '')
        self.assertFalse(window.save_button.get_visible())

    def test_lock_removes_metadata_from_edit_picker(self):
        window = self.browser_window()
        window.edit_selector.set_selected(1)
        window.receive(0, {'kind': 'status', 'vault': 'locked'})
        self.assertEqual(window.edit_choices, [])
        self.assertEqual(window.edit_model.get_n_items(), 1)
        self.assertIsNone(window.edit_selection)
        self.assertFalse(window.edit_picker_box.get_visible())
        self.assertFalse(window.save_button.get_visible())

    def test_controls_show_only_for_selected_browser_entry(self):
        window = self.browser_window()
        window.entry_list.unselect_all()
        self.assertFalse(window.selection_actions.get_visible())
        window.entry_list.select_row(window.entry_list.get_first_child())
        self.assertTrue(window.selection_actions.get_visible())
        self.assertFalse(hasattr(window, 'edit_button'))
        self.assertFalse(hasattr(window, 'add_button'))
        self.assertFalse(hasattr(window, 'refresh_button'))

    def test_editor_fields_and_save_button_follow_actual_changes(self):
        window = self.browser_window()
        self.assertFalse(window.field_boxes['username'].get_visible())
        self.assertFalse(window.field_boxes['password'].get_visible())
        window.edit_selector.set_selected(1)
        self.assertFalse(window.field_boxes['username'].get_visible())
        self.assertFalse(window.save_button.get_visible())
        window.change_username.set_active(True)
        self.assertTrue(window.field_boxes['username'].get_visible())
        self.assertFalse(window.save_button.get_visible())
        window.entry_fields['username'].set_text('')
        self.assertTrue(window.save_button.get_visible())
        window.change_password.set_active(True)
        self.assertFalse(window.save_button.get_visible())
        window.entry_fields['password'].set_text('Replacement123!')
        self.assertTrue(window.field_boxes['password'].get_visible())
        self.assertTrue(window.save_button.get_visible())

    def test_add_mode_has_save_only_when_required_fields_are_filled(self):
        window = self.browser_window()
        window.mode.set_selected(0)
        self.assertFalse(window.edit_picker_box.get_visible())
        self.assertTrue(window.field_boxes['site'].get_visible())
        self.assertFalse(window.save_button.get_visible())
        window.entry_fields['site'].set_text('New account')
        self.assertFalse(window.save_button.get_visible())
        window.entry_fields['password'].set_text('New123!')
        self.assertTrue(window.save_button.get_visible())

    def test_reveal_toggle_only_shows_for_nonempty_password_field(self):
        window = self.browser_window()
        window.mode.set_selected(0)
        self.assertFalse(window.reveal.get_visible())
        window.entry_fields['password'].set_text('New123!')
        self.assertTrue(window.reveal.get_visible())
        window.reveal.set_active(True)
        window.entry_fields['password'].set_text('')
        self.assertFalse(window.reveal.get_visible())
        self.assertFalse(window.reveal.get_active())

    def test_connection_pairing_buttons_are_contextual(self):
        window = self.browser_window()
        self.assertFalse(window.pair_button.get_visible())
        self.assertTrue(window.pair_options.get_visible())
        window.paired = False
        window.update_controls()
        self.assertTrue(window.pair_button.get_visible())
        self.assertFalse(window.pair_options.get_visible())
        window.unlocked = False
        window.update_controls()
        self.assertFalse(window.pair_button.get_visible())

    def test_remember_delay_button_appears_only_for_unsaved_preference(self):
        import tempfile
        from vault_companion.preferences import Preferences
        with tempfile.TemporaryDirectory() as root:
            self.window = MainWindow(self.application, demo=True, preferences=Preferences(root))
            self.assertFalse(self.window.save_preferences_button.get_visible())
            self.window.typing_delay.set_value(10)
            self.assertTrue(self.window.save_preferences_button.get_visible())
            self.window.save_preferences()
            self.assertFalse(self.window.save_preferences_button.get_visible())
            self.assertEqual(Preferences(root).read(), 10)

    def test_open_sidebar_keeps_pending_action_footer_available(self):
        window = self.browser_window()
        window.sidebar_button.set_active(True)
        window.delete_selected()
        self.assertTrue(window.action_footer.get_visible())
        self.assertGreaterEqual(window.sidebar.get_margin_bottom(), 130)


    def test_background_refresh_does_not_leave_loading_or_cancel_when_finished(self):
        window = self.browser_window()
        window.action_feedback = False
        window.operation_message.set_text('')
        window.receive(0, {'kind': 'catalog_loading'})
        self.assertTrue(window.cancel_button.get_visible())
        window.receive(0, {'kind': 'catalog', 'entries': []})
        self.assertFalse(window.cancel_button.get_visible())
        self.assertFalse(window.action_footer.get_visible())

    def test_refresh_preserves_verified_result_instead_of_stale_loading(self):
        window = self.browser_window()
        window.receive(0, {'kind': 'result', 'operation': 'manage_update', 'state': 'saved'})
        message = window.operation_message.get_text()
        window.receive(0, {'kind': 'catalog_loading'})
        window.receive(0, {'kind': 'catalog', 'entries': []})
        self.assertEqual(window.operation_message.get_text(), message)
        self.assertIn('Verified', window.operation_message.get_text())
        self.assertFalse(window.cancel_button.get_visible())

    def test_hiding_changed_password_field_remasks_its_draft(self):
        window = self.browser_window()
        window.edit_selector.set_selected(1)
        window.change_password.set_active(True)
        window.entry_fields['password'].set_text('Draft123!')
        window.reveal.set_active(True)
        self.assertTrue(window.entry_fields['password'].get_visibility())
        window.change_password.set_active(False)
        self.assertFalse(window.field_boxes['password'].get_visible())
        self.assertFalse(window.reveal.get_active())
        self.assertFalse(window.entry_fields['password'].get_visibility())


    def test_invalid_entry_shows_feedback_without_sending_or_pending_cancel(self):
        window = self.browser_window()
        window.mode.set_selected(0)
        window.entry_fields['site'].set_text('New account')
        window.entry_fields['username'].set_text('bad\tname')
        window.entry_fields['password'].set_text('New123!')
        window.send_entry()
        window.connection.submit.assert_not_called()
        self.assertTrue(window.operation_message.get_visible())
        self.assertIn('Control characters', window.operation_message.get_text())
        self.assertFalse(window.cancel_button.get_visible())


    def test_pairing_code_explains_physical_approval(self):
        window = self.browser_window()
        window.current_operation = 'pair'
        window.busy = True
        window.receive(0, {'kind': 'pair_code', 'code': '123456'})
        text = window.operation_message.get_text()
        self.assertIn('123456', text)
        self.assertIn('>Approve', text)
        self.assertIn('short-click', text)
        self.assertIn('holding rejects', text)
        self.assertTrue(window.operation_message.get_visible())

    def test_pairing_rejection_shows_retry_guidance(self):
        window = self.browser_window()
        window.current_operation = 'pair'
        window.busy = True
        window.receive(0, {'kind': 'result', 'operation': 'pair', 'state': 'rejected'})
        self.assertFalse(window.busy)
        self.assertIn('turn to Approve', window.operation_message.get_text())
        self.assertTrue(window.operation_message.get_visible())


    def advanced_window(self):
        window = self.browser_window()
        window.advanced = True
        window.update_controls()
        return window

    def test_v08_filters_favourites_and_folder_without_changing_entry_targets(self):
        window = self.advanced_window()
        window.receive(0, {'kind': 'catalog', 'entries': [
            {'catalog': 'aa'*16, 'target': 'bb'*16, 'site': 'Mail', 'username': 'alice', 'folder': 'Work', 'favourite': False, 'sequence': ['password']},
            {'catalog': 'aa'*16, 'target': 'cc'*16, 'site': 'Game', 'username': 'bob', 'folder': 'Personal', 'favourite': True, 'sequence': ['username', 'tab', 'password']}]})
        self.assertEqual(window.entry_list.get_first_child().metadata['target'], 'cc'*16)
        window.folder_filter.set_selected(window.folder_choices.index('Work'))
        self.assertEqual(window.entry_list.get_first_child().metadata['target'], 'bb'*16)
        window.favourites_filter.set_active(True)
        self.assertIsNone(window.entry_list.get_first_child())

    def test_v08_edit_metadata_without_requesting_password(self):
        window = self.advanced_window()
        window.start_edit()
        window.edit_selector.set_selected(1)
        window.change_options.set_active(True)
        window.folder_entry.set_text('Work')
        window.favourite_entry.set_active(True)
        window.sequence_entry.set_text('password, tab')
        window.send_entry()
        window.connection.submit.assert_called_once_with('manage_update', {'catalog': 'aa'*16, 'target': 'bb'*16, 'changes': {'folder': 'Work', 'favourite': True, 'sequence': ['password', 'tab']}})

    def test_v08_lock_button_clears_drafts_and_requests_urgent_lock_while_busy(self):
        window = self.advanced_window()
        window.entry_fields['password'].set_text('TemporarySecret!')
        window.folder_entry.set_text('Work')
        window.busy = True
        window.lock_pico()
        window.connection.submit.assert_called_once_with('lock')
        self.assertEqual(window.entry_fields['password'].get_text(), '')
        self.assertEqual(window.folder_entry.get_text(), '')
        self.assertEqual(window.credentials, [])
        self.assertFalse(window.unlocked)
        window.receive(0, {'kind': 'locked'})
        self.assertFalse(window.busy)
        self.assertEqual(window.fields['vault'].get_text(), 'Locked')

    def test_v08_sequence_builder_adds_and_removes_exact_steps(self):
        window = self.advanced_window()
        window.sequence_entry.set_text('password')
        window.sequence_step.set_selected(2)
        window.append_sequence_step()
        self.assertEqual(window.entry_options()['sequence'], ['password', 'tab'])
        window.remove_sequence_step()
        self.assertEqual(window.entry_options()['sequence'], ['password'])
        window.sequence_entry.set_text('enter')
        with self.assertRaises(ValueError):
            window.entry_options()

if __name__ == '__main__':
    unittest.main()
