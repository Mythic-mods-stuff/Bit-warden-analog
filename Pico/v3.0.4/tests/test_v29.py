import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from test_vault import App, Hardware, PAYLOAD, Keyboard
from vault_app import crypto, storage
from vault_app.auth import Attempts
from vault_app.entry_options import validate_options
from vault_app.hid import SequencePlan, Sender, SHIFT, TAB, ENTER
from vault_app.screens import Editor
from vault_app.storage import Store


class ReplacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old_material, cls.old_keys = crypto.new_material('123456')
        cls.new_material, cls.new_keys = crypto.new_material('654321')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(str(self.root / 'vault'))
        self.store.save(copy.deepcopy(PAYLOAD), self.old_material, self.old_keys)
        self.store.save(copy.deepcopy(PAYLOAD), self.old_material, self.old_keys)

    def test_rekey_verifies_both_new_snapshots_and_old_backup_keeps_old_pin(self):
        backup = self.store.export_snapshot(self.old_keys)
        self.store.replace(PAYLOAD, self.new_material, self.new_keys)
        self.assertEqual(self.store.open('654321')[0], PAYLOAD)
        with self.assertRaises(crypto.WrongPIN):
            self.store.open('123456')
        for slot in ('a', 'b'):
            blob = storage.read_json(self.store.path('vault-' + slot + '.json'))
            self.assertEqual(crypto.unseal(blob, self.new_keys), PAYLOAD)
            self.assertNotEqual(blob['salt'], self.old_material['salt'])
        self.assertEqual(crypto.unseal(backup, crypto.unlock_keys(backup, '123456')), PAYLOAD)
        self.assertFalse(storage.exists(self.store.path('replace.pending')))

    def test_each_partial_write_keeps_a_verified_recovery_path(self):
        for fail_at in range(1, 5):
            with self.subTest(fail_at=fail_at), tempfile.TemporaryDirectory() as directory:
                store = Store(str(Path(directory) / 'vault'))
                store.save(PAYLOAD, self.old_material, self.old_keys)
                store.save(PAYLOAD, self.old_material, self.old_keys)
                original = storage.write_checked
                count = [0]
                def partial(path, value):
                    count[0] += 1
                    if count[0] == fail_at:
                        Path(path).write_text('{')
                        raise OSError('power loss')
                    return original(path, value)
                with patch.object(storage, 'write_checked', side_effect=partial):
                    with self.assertRaises(OSError):
                        store.replace(PAYLOAD, self.new_material, self.new_keys)
                reboot = Store(store.root)
                if fail_at == 1:
                    self.assertEqual(reboot.open('123456')[0], PAYLOAD)
                else:
                    with self.assertRaises(crypto.IntegrityError):
                        reboot.open('654321')
                    self.assertEqual(reboot.open('654321', recovery=True)[0], PAYLOAD)
                    self.assertEqual(reboot.open('654321')[0], PAYLOAD)

    def test_old_pin_can_recover_before_original_copies_are_replaced(self):
        original = storage.write_checked
        def fail(path, value):
            if path.endswith('vault-a.json'):
                Path(path).write_text('{')
                raise OSError('power loss')
            return original(path, value)
        with patch.object(storage, 'write_checked', side_effect=fail):
            with self.assertRaises(OSError):
                self.store.replace(PAYLOAD, self.new_material, self.new_keys)
        self.assertEqual(Store(self.store.root).open('123456', recovery=True)[0], PAYLOAD)
        self.assertEqual(Store(self.store.root).open('123456')[0], PAYLOAD)

    def test_wrong_recovery_pin_does_not_modify_staged_or_original_files(self):
        original = storage.write_checked
        def fail(path, value):
            if path.endswith('vault-a.json'):
                raise OSError('power loss')
            return original(path, value)
        with patch.object(storage, 'write_checked', side_effect=fail):
            with self.assertRaises(OSError):
                self.store.replace(PAYLOAD, self.new_material, self.new_keys)
        before = {p.name: p.read_bytes() for p in Path(self.store.root).iterdir()}
        with self.assertRaises(crypto.WrongPIN):
            Store(self.store.root).open('111111', recovery=True)
        self.assertEqual(before, {p.name: p.read_bytes() for p in Path(self.store.root).iterdir()})

    def test_marker_removal_failure_requires_explicit_recovery(self):
        original = storage.os.remove
        def fail(path):
            if path.endswith('replace.pending'):
                raise OSError('power loss')
            return original(path)
        with patch.object(storage.os, 'remove', side_effect=fail):
            with self.assertRaises(OSError):
                self.store.replace(PAYLOAD, self.new_material, self.new_keys)
        self.assertEqual(Store(self.store.root).open('654321', recovery=True)[0], PAYLOAD)

    def test_pin_screen_checks_current_pin_and_locks_after_change(self):
        app = App(Hardware())
        app.store = self.store
        app.attempts = Attempts(str(self.root))
        app.entries = copy.deepcopy(PAYLOAD['entries'])
        app.keys, app.material, app.unlocked = self.old_keys, self.old_material, True
        app.route('change_pin')
        for value in ('123456', '654321', '654321'):
            app.screen.value = value
            app.editor_done()
        self.assertFalse(app.unlocked)
        self.assertIsNone(app.keys)
        self.assertEqual(self.store.open('654321')[0], PAYLOAD)


class TimingTests(unittest.TestCase):
    def entry(self, **changes):
        return dict(PAYLOAD['entries'][0], **changes)

    def test_wait_and_shift_tab_produce_exact_output_with_no_implicit_enter(self):
        entry = self.entry(sequence=['password', {'wait': 2}, 'shift_tab', 'username'])
        plan = list(SequencePlan(entry, 'US'))
        self.assertIn(('wait', 2), plan)
        self.assertIn((SHIFT, 43), plan)
        self.assertNotIn(ENTER, plan)

    def test_waits_are_nonblocking_and_trailing_wait_completes_after_deadline(self):
        keyboard = Keyboard()
        sender = Sender(keyboard)
        sender.start([TAB, ('wait', 2), ENTER, ('wait', 1)], 0)
        sender.tick(0)
        sender.tick(.1)
        sender.tick(1)
        self.assertEqual(keyboard.reports, [TAB])
        sender.tick(2.1)
        self.assertEqual(keyboard.reports, [TAB, ENTER])
        self.assertFalse(sender.tick(2.2))
        self.assertFalse(sender.tick(3))
        self.assertTrue(sender.tick(3.2))
        self.assertFalse(sender.busy)

    def test_wait_can_be_cancelled_without_later_output(self):
        keyboard = Keyboard()
        sender = Sender(keyboard)
        sender.start([('wait', 30), ENTER], 0)
        sender.tick(0)
        sender.cancel()
        sender.tick(40)
        self.assertEqual(keyboard.reports, [])
        sender.start([ENTER], 41)
        self.assertTrue(sender.tick(41))
        self.assertEqual(keyboard.reports, [ENTER])

    def test_step_types_wait_bounds_and_profiles_are_strict(self):
        for values in ({'sequence': ['password', {'wait': True}]}, {'sequence': ['password', {'wait': 31}]}, {'sequence': ['password', {'wait': 30}, {'wait': 30}, {'wait': 1}]}, {'typing_delay': True}, {'typing_layout': 'UK'}):
            with self.assertRaises(ValueError):
                validate_options(self.entry(**values))
        validate_options(self.entry(typing_layout='DE', typing_delay=0, sequence=['password', {'wait': 30}, {'wait': 30}]))

    def test_local_profile_changes_layout_and_defers_output(self):
        app = App(Hardware())
        entry = self.entry(username='z', typing_layout='DE', typing_delay=5)
        app.entries, app.entry_index, app.unlocked = [entry], 0, True
        app.typing_mode = 'username'
        with patch('vault_app.app.time.monotonic', return_value=10):
            app.start_typing()
        self.assertEqual(app.sender.next_at, 15)
        app.sender.tick(14)
        self.assertEqual(app.hw.keyboard.reports, [])
        app.sender.tick(15)
        self.assertEqual(app.hw.keyboard.reports[0], (28,))
