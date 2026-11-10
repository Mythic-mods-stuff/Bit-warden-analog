import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_vault import App, Hardware, DUMMY
import test_management as management_tests
from vault_app.typing_config import TypingConfig
from vault_app.hid import OutputPlan
from vault_app.browser_config import BrowserConfig


class InstantTypingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = TypingConfig(str(self.root / 'typing.json'))
        self.config.save(False)
        self.app = App(Hardware())
        self.app.typing_config = self.config
        self.app.browser_config = BrowserConfig(str(self.root / 'browser.json'))
        self.app.entries = [dict(DUMMY[0])]
        self.app.entry_index = 0
        self.app.unlocked = True

    def test_missing_config_defaults_on_but_malformed_defaults_off(self):
        Path(self.config.path).unlink()
        self.assertTrue(self.config.enabled())
        Path(self.config.path + '.tmp').write_text('{"instant_typing": false}')
        self.assertTrue(self.config.enabled())
        for value in ('{', '[]', 'null', '{"instant_typing": 1}', '{"instant_typing": "true"}', '{"instant_typing": true, "extra": false}', ' ' * 129 + '{"instant_typing": true}'):
            Path(self.config.path).write_text(value)
            self.assertFalse(self.config.enabled())

    def test_unreadable_preference_does_not_enable_instant_typing(self):
        with patch.object(self.config, 'read', side_effect=PermissionError(13, 'dummy failure')):
            self.assertFalse(self.config.enabled())
        with patch.object(self.config, 'read', side_effect=OSError(5, 'dummy failure')):
            self.assertFalse(self.config.enabled())

    def test_saved_off_keeps_separate_confirmation_for_all_modes(self):
        for mode in ('username', 'password', 'both'):
            self.app.action('type:' + mode)
            self.assertEqual(self.app.state, 'type_confirm')
            self.assertEqual(self.app.screen.selected, 0)
            self.assertIsNone(self.app.sender)
            self.assertEqual(self.app.hw.keyboard.reports, [])

    def test_default_on_skips_prompt_and_preserves_output_for_all_modes(self):
        Path(self.config.path).unlink()
        for mode in ('username', 'password', 'both'):
            self.app.hw.keyboard.reports.clear()
            self.app.action('type:' + mode)
            self.assertEqual(self.app.state, 'typing')
            while self.app.sender.busy:
                self.app.sender.tick(1e20)
            expected = list(OutputPlan(DUMMY[0]['username'], DUMMY[0]['password'], mode, 'US'))
            self.assertEqual(self.app.hw.keyboard.reports, expected)

    def test_setting_persists_and_can_be_disabled(self):
        self.app.action('instant_typing')
        self.assertTrue(TypingConfig(self.config.path).enabled())
        self.assertTrue(all(len(row) <= 20 for row in self.app.notice_lines))
        restarted = App(Hardware())
        restarted.typing_config = TypingConfig(self.config.path)
        self.assertTrue(restarted.typing_config.enabled())
        self.app.action('instant_typing')
        self.assertFalse(self.config.enabled())
        self.app.action('type:password')
        self.assertEqual(self.app.state, 'type_confirm')

    def test_locked_session_cannot_enable_setting(self):
        self.app.unlocked = False
        self.app.action('instant_typing')
        self.assertEqual(self.app.state, 'locked')
        self.assertFalse(self.config.enabled())
        self.assertTrue(Path(self.config.path).exists())

    def test_failed_save_does_not_enable_from_uncommitted_temporary_file(self):
        with patch('vault_app.typing_config.os.rename', side_effect=OSError('dummy failure')):
            with self.assertRaises(OSError):
                self.config.save(True)
        self.assertFalse(self.config.enabled())
        self.app.action('type:password')
        self.assertEqual(self.app.state, 'type_confirm')

    def test_usb_and_character_validation_still_prevent_output(self):
        self.config.save(True)
        self.app.hw.connected = False
        self.app.action('type:password')
        self.assertIsNone(self.app.sender)
        self.assertEqual(self.app.notice_lines[0], 'USB not ready')
        self.app.hw.connected = True
        self.app.entries[0]['password'] = '\u2603'
        self.app.action('type:password')
        self.assertIsNone(self.app.sender)
        self.assertEqual(self.app.notice_lines[0], 'Unsupported symbol')
        self.assertEqual(self.app.hw.keyboard.reports, [])

    def test_firefox_combined_typing_still_requires_companion(self):
        self.config.save(True)
        self.app.browser_config.save(True)
        self.app.action('type:both')
        self.assertIsNone(self.app.sender)
        self.assertEqual(self.app.notice_lines[0], 'Firefox focus is On')
        self.assertEqual(self.app.hw.keyboard.reports, [])


class CompanionApprovalTests(unittest.TestCase):
    setUp = management_tests.ManagementTests.setUp
    auth = management_tests.ManagementTests.auth
    exchange = management_tests.ManagementTests.exchange
    paired = management_tests.ManagementTests.paired
    message = management_tests.ManagementTests.message
    catalog = management_tests.ManagementTests.catalog
    begin = management_tests.ManagementTests.begin

    def test_instant_typing_does_not_approve_companion_request(self):
        self.app.typing_config = TypingConfig(str(self.root / 'typing.json'))
        self.app.typing_config.save(True)
        result, _, _ = self.begin()
        self.assertEqual(result['state'], 'pending')
        self.assertEqual(self.app.state, 'remote_confirm')
        self.assertFalse(self.app.remote_choice)
        self.assertEqual(self.app.hw.keyboard.reports, [])
        self.protocol.decide(False)
        self.assertEqual(self.protocol.pending['state'], 'rejected')
