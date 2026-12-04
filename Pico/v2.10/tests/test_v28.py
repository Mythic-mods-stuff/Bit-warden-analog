import copy
import time
import unittest
from unittest.mock import patch

from test_vault import App, Hardware, PAYLOAD
from vault_app import crypto
from vault_app.hid import SequencePlan, OutputPlan, TAB, ENTER
from vault_app.screens import Editor
import test_management as management_tests


class EntryOptionsTests(unittest.TestCase):
    def test_old_payload_remains_unmodified_and_new_options_roundtrip(self):
        material, keys = crypto.new_material('123456')
        original = copy.deepcopy(PAYLOAD)
        self.assertEqual(crypto.unseal(crypto.seal(original, material, keys, 1), keys), original)
        self.assertEqual(set(original['entries'][0]), {'site', 'username', 'password'})
        updated = copy.deepcopy(original)
        updated['entries'][0].update(folder='Work', favourite=True, sequence=['password', 'tab', 'username'])
        blob = crypto.seal(updated, material, keys, 2)
        self.assertEqual(crypto.unseal(blob, keys), updated)
        self.assertNotIn('Work', blob['ciphertext'])

    def test_invalid_metadata_and_unknown_steps_are_rejected(self):
        entry = dict(PAYLOAD['entries'][0])
        for changes in ({'folder': 'x'*21}, {'folder': ' leading'}, {'folder': '秘密'}, {'favourite': 1}, {'sequence': []}, {'sequence': ['enter']}, {'sequence': ['password', 'shell']}, {'sequence': ['password']*13}, {'other': 'value'}):
            with self.assertRaises(ValueError):
                crypto.check_entries([dict(entry, **changes)])

    def test_custom_sequence_has_exact_order_and_no_implicit_enter(self):
        entry = dict(PAYLOAD['entries'][0], sequence=['password', 'tab', 'tab', 'username'])
        expected = list(OutputPlan(entry['username'], entry['password'], 'password', 'US', enter=False)) + [TAB, TAB] + list(OutputPlan(entry['username'], entry['password'], 'username', 'US', enter=False))
        result = list(SequencePlan(entry, 'US'))
        self.assertEqual(result, expected)
        self.assertNotIn(ENTER, result)

    def test_preflight_rejects_late_invalid_characters_empty_fields_and_long_output(self):
        entry = dict(PAYLOAD['entries'][0], sequence=['username', 'password'], password='snowman☃')
        with self.assertRaises(ValueError):
            SequencePlan(entry, 'US')
        with self.assertRaises(ValueError):
            SequencePlan(dict(entry, username=''), 'US')
        with self.assertRaisesRegex(ValueError, 'SEQUENCE_TOO_LONG'):
            SequencePlan(dict(entry, password='a'*512, sequence=['password']*12), 'US')


class CursorTests(unittest.TestCase):
    def move(self, editor, amount):
        editor.choice = editor.options().index('Cursor')
        editor.handle(0, 'click')
        editor.handle(amount, None)
        editor.handle(0, 'click')

    def test_insert_and_backspace_in_middle(self):
        editor = Editor('User', value='abcd')
        self.move(editor, -2)
        editor.group = 'abc'
        editor.choice = editor.options().index('x')
        editor.handle(0, 'click')
        self.assertEqual(editor.value, 'abxcd')
        editor.choice = editor.options().index('Delete')
        editor.handle(0, 'click')
        self.assertEqual(editor.value, 'abcd')
        self.assertEqual(editor.cursor, 2)

    def test_cursor_bounds_masking_and_hold_do_not_discard_draft(self):
        editor = Editor('Password', value='Secret123!', secret=True)
        editor.choice = editor.options().index('Cursor')
        editor.handle(0, 'click')
        editor.handle(-1000, None)
        self.assertEqual(editor.cursor, 0)
        self.assertNotIn('Secret', '\n'.join(editor.lines()))
        editor.handle(1000, None)
        self.assertEqual(editor.cursor, len(editor.value))
        editor.handle(0, 'hold')
        self.assertEqual(editor.value, 'Secret123!')
        self.assertFalse(editor.moving_cursor)
        editor.handle(0, 'hold')
        self.assertEqual(editor.value, '')

    def test_pin_editor_has_unchanged_options(self):
        self.assertEqual(Editor('PIN', pin=True).options(), list('0123456789') + ['Delete', 'Done'])


class FeatureFlowTests(unittest.TestCase):
    setUp = management_tests.ManagementTests.setUp
    exchange = management_tests.ManagementTests.exchange
    paired = management_tests.ManagementTests.paired
    auth = management_tests.ManagementTests.auth
    message = management_tests.ManagementTests.message
    catalog = management_tests.ManagementTests.catalog
    begin = management_tests.ManagementTests.begin
    poll = management_tests.ManagementTests.poll
    finish_write = management_tests.ManagementTests.finish_write

    def test_metadata_update_requires_approval_and_verified_write(self):
        self.protocol.extended = True
        result, _, _ = self.begin('entry_update', changes={'folder': 'Work', 'favourite': True, 'sequence': ['password']})
        self.assertEqual(result['state'], 'pending')
        self.assertNotIn('folder', self.app.entries[0])
        self.assertEqual(self.app.remote_title, 'Update entry options')
        self.assertIn('Sequence: password', ''.join(self.app.remote_details))
        self.finish_write()
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'][0]['folder'], 'Work')
        self.assertTrue(payload['entries'][0]['favourite'])
        self.assertEqual(payload['entries'][0]['sequence'], ['password'])

    def test_folders_and_favourites_keep_stable_entry_targets(self):
        entries = [dict(self.app.entries[0], folder='Work'), dict(self.app.entries[1], favourite=True)]
        self.app.save_payload(entries=entries)
        self.app.route('accounts')
        self.assertEqual(self.app.order, [1, 0])
        self.app.action('folder_filter:Work')
        self.assertEqual(self.app.order, [0])
        self.assertEqual(self.app.screen.items[0][1], 'entry:0')
        self.app.action('favourites_filter')
        self.assertEqual(self.app.order, [])
        self.app.action('folder_all')
        self.assertEqual(self.app.order, [1])

    def test_local_custom_typing_uses_saved_sequence(self):
        self.app.entries[0]['sequence'] = ['password', 'tab']
        self.app.typing_config = type('Config', (), {'enabled': lambda self: True})()
        self.app.action('type:custom')
        while self.app.sender.busy:
            self.app.sender.tick(1e20)
        self.assertEqual(self.app.hw.keyboard.reports[-1], TAB)
        self.assertNotIn(ENTER, self.app.hw.keyboard.reports)

    def test_remote_lock_cancels_countdown_clears_keys_and_invalidates_catalog(self):
        self.protocol.extended = True
        self.begin()
        self.protocol.decide(True)
        self.assertEqual(self.app.state, 'remote_countdown')
        result = self.auth('lock', operation='22'*16)
        self.assertEqual(result, {'ok': True, 'state': 'locked'})
        self.assertFalse(self.app.unlocked)
        self.assertIsNone(self.app.keys)
        self.assertEqual(self.app.entries, [])
        self.assertIsNone(self.protocol.management.catalog)
        self.assertFalse(self.protocol.commit_after_reply)
        self.assertEqual(self.app.hw.keyboard.reports, [])
        self.assertEqual(self.auth('lock', operation='33'*16)['state'], 'locked')

    def test_failed_save_never_changes_entry_options(self):
        self.protocol.extended = True
        self.begin('entry_update', changes={'favourite': True})
        self.protocol.decide(True)
        with patch.object(self.app.store, 'save', side_effect=OSError('dummy failure')):
            self.protocol.commit()
        self.assertEqual(self.protocol.pending['state'], 'uncertain')
        self.assertFalse(self.app.unlocked)
        payload, _, _ = self.app.store.open('123456')
        self.assertNotIn('favourite', payload['entries'][0])
