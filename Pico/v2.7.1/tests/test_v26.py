import errno
import unittest
from unittest.mock import patch

import test_management as management_tests
from vault_app.display import text_rows
from vault_app.display_lcd import LCD
from vault_app.errors import failure_notice
from vault_app.companion import safe_error
from vault_app.screens import Editor, Menu


class ReliabilityTests(unittest.TestCase):
    setUp = management_tests.ManagementTests.setUp
    exchange = management_tests.ManagementTests.exchange
    paired = management_tests.ManagementTests.paired

    def editor(self):
        editor = Editor('Password', value='keep-me', secret=True, allow_random=True)
        editor.choice = editor.options().index('Random')
        editor.handle(0, 'click')
        return editor

    def test_random_acceleration_slow_fast_reverse_and_pause(self):
        editor = self.editor()
        with patch('vault_app.screens.time.monotonic', side_effect=[1, 1.05, 1.1, 2]):
            editor.handle(1, None)
            self.assertEqual(editor.random_length, 11)
            editor.handle(1, None)
            self.assertEqual(editor.random_length, 19)
            editor.handle(-1, None)
            self.assertEqual(editor.random_length, 18)
            editor.handle(-1, None)
            self.assertEqual(editor.random_length, 17)
        self.assertEqual(editor.value, 'keep-me')

    def test_random_acceleration_clamps_and_cancel_preserves_field(self):
        editor = self.editor()
        with patch('vault_app.screens.time.monotonic', side_effect=[1, 1.05, 1.1]):
            editor.handle(1, None)
            editor.handle(1000, None)
            self.assertEqual(editor.random_length, 512)
            editor.handle(-1000, None)
            self.assertEqual(editor.random_length, len(editor.random_groups))
        editor.handle(0, 'hold')
        self.assertEqual(editor.value, 'keep-me')
        editor.handle(0, 'click')
        self.assertEqual(editor.random_length, 10)
        self.assertIsNone(editor.length_turned_at)

    def test_pin_and_menu_movements_do_not_accelerate(self):
        editor = Editor('PIN', secret=True, pin=True)
        menu = Menu('Confirm', [('Reject', 'no'), ('Approve', 'yes')])
        with patch('vault_app.screens.time.monotonic', side_effect=AssertionError('No clock needed')):
            editor.handle(1, None)
            editor.handle(1, None)
            menu.handle(1, None)
        self.assertEqual(editor.choice, 2)
        self.assertEqual(menu.selected, 1)
        self.assertIsNone(editor.random_length)

    def test_editor_count_and_mask_respect_renderer_width(self):
        editor = Editor('Password', value='S'*512, secret=True)
        rows = editor.lines(width=12)
        self.assertIn('512/512', rows[0])
        self.assertEqual(rows[1], '*'*12)
        self.assertNotIn('S'*2, ''.join(rows))
        pin = Editor('PIN', value='123456', secret=True, pin=True)
        self.assertEqual(pin.lines()[0], 'PIN')

    def test_random_help_fits_lcd(self):
        self.assertTrue(all(len(line) <= 20 for line in self.editor().lines()))

    def test_typing_errors_do_not_blame_sd(self):
        for state in ('type_confirm', 'typing', 'remote_countdown', 'remote_typing', 'remote_focus'):
            rows = failure_notice(state, OSError(errno.EIO, 'secret'))
            self.assertEqual(rows[0], 'USB typing failed')
            self.assertNotIn('SD', ''.join(rows))
            self.assertNotIn('secret', ''.join(rows))
        self.assertEqual(failure_notice('remote_confirm', TypeError('secret'), typing=True)[0], 'USB typing failed')

    def test_storage_capacity_readonly_and_write_failures_are_distinct(self):
        self.assertEqual(failure_notice('save_entry', ValueError('VAULT_FULL'))[0], 'Vault capacity full')
        self.assertEqual(failure_notice('save_entry', OSError(30))[0], 'Storage read-only')
        self.assertEqual(failure_notice('save_entry', OSError(28))[0], 'Storage full')
        self.assertEqual(failure_notice('save_entry', OSError(5))[0], 'Save not confirmed')
        self.assertEqual(failure_notice('settings', OSError(5))[0], 'Setting not saved')

    def test_memory_reset_and_internal_errors_are_sanitized(self):
        self.assertEqual(failure_notice('typing', MemoryError('secret'))[0], 'Low memory')
        self.assertEqual(failure_notice('typing', OSError(5), reset=True)[0], 'Reset unfinished')
        self.assertNotIn('secret', ''.join(failure_notice('main', RuntimeError('secret'))))
        for state in ('main', 'save_entry', 'typing'):
            self.assertTrue(all(len(line) <= 20 for line in failure_notice(state, OSError(5))[:3]))

    def test_handling_typing_failure_locks_and_discards_secrets(self):
        self.app.state = 'type_confirm'
        self.app.handle_failure(TypeError('private-value'))
        self.assertFalse(self.app.unlocked)
        self.assertIsNone(self.app.keys)
        self.assertEqual(self.app.entries, [])
        self.assertEqual(self.app.notice_lines[0], 'USB typing failed')
        self.assertNotIn('private-value', ''.join(self.app.notice_lines))

    def test_frame_creation_does_not_write_display(self):
        self.app.notice('Ready', 'Dummy status')
        with patch.object(self.app.hw.display, 'show', side_effect=AssertionError('No display I/O')):
            rows = self.app.frame(0)
        self.assertEqual(rows[0], 'Ready')

    def test_text_renderer_normalizes_dimensions_without_hardware(self):
        self.assertEqual(text_rows(['abäcdef', 'X'], columns=4, rows=3), ['ab?c', 'X   ', '    '])
        with self.assertRaises(ValueError):
            text_rows([], columns=0)

    def test_lcd_renderer_keeps_cached_writes(self):
        lcd = LCD.__new__(LCD)
        lcd.lines = [None]*4
        commands, characters = [], []
        lcd.command = commands.append
        lcd.character = characters.append
        lcd.show(['Ready'])
        self.assertEqual(commands, [128, 192, 148, 212])
        self.assertEqual(len(characters), 80)
        lcd.show(['Ready'])
        self.assertEqual(len(characters), 80)
        lcd.show(['Changed'])
        self.assertEqual(len(characters), 100)

    def test_protocol_error_codes_do_not_echo_exceptions(self):
        self.assertEqual(safe_error(OSError(5, 'private-value')), 'IO_FAILED')
        self.assertEqual(safe_error(MemoryError('private-value')), 'LOW_MEMORY')
        self.assertEqual(safe_error(TypeError('private-value')), 'ACTION_FAILED')
