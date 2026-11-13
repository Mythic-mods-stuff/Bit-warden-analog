import json
import time
import types
import unittest
from unittest.mock import patch

import test_updates as updates
from test_updates import FIRST, SECOND
from vault_app import crypto


class ManagementTests(unittest.TestCase):
    setUp = updates.UpdateTests.setUp
    exchange = updates.UpdateTests.exchange
    paired = updates.UpdateTests.paired
    auth = updates.UpdateTests.auth
    message = updates.UpdateTests.message

    def catalog(self, index=0):
        header = self.auth('catalog_start')
        row = self.auth('catalog_get', catalog=header['catalog'], index=index)
        self.assertTrue(row['ok'])
        return header, row

    def begin(self, action='entry_type', index=0, **fields):
        header, row = self.catalog(index)
        self.operation_id = '%032x' % (self.counter + 100)
        if action == 'entry_type':
            fields.setdefault('mode', 'both')
            fields.setdefault('delay', 5)
        result = self.auth(action, operation=self.operation_id, catalog=header['catalog'], target=row['target'], **fields)
        return result, header, row

    def poll(self, cancel=False):
        return self.auth('entry_cancel' if cancel else 'entry_poll', operation=self.operation_id)

    def finish_write(self):
        self.protocol.decide(True)
        self.assertEqual(self.poll()['state'], 'saving')
        self.protocol.commit()
        self.assertEqual(self.poll()['state'], 'saved')

    def test_catalog_is_authenticated_unlocked_and_never_returns_passwords(self):
        self.app.last_activity = 0
        header, row = self.catalog()
        self.assertEqual(set(header), {'ok', 'state', 'catalog', 'count'})
        self.assertEqual(header['count'], 2)
        self.assertEqual(bytes.fromhex(row['site']).decode(), FIRST['site'])
        self.assertEqual(bytes.fromhex(row['username']).decode(), FIRST['username'])
        self.assertNotIn('password', json.dumps(row))
        self.assertNotIn(FIRST['password'], json.dumps(row))
        self.assertNotIn(crypto.hex_encode(FIRST['password'].encode()), json.dumps(row))
        self.assertEqual(self.app.last_activity, 0)
        self.app.lock()
        self.assertEqual(self.auth('catalog_start')['error'], 'LOCKED')
        self.assertIsNone(self.protocol.management.catalog)

    def test_metadata_handles_maximum_unicode_without_oversized_reply(self):
        self.app.entries[0] = dict(FIRST, site='💥'*32, username='💥'*64)
        _, row = self.catalog()
        self.assertEqual(bytes.fromhex(row['username']).decode(), '💥'*64)
        self.assertLess(len(self.protocol.tx), 2048)

    def test_old_catalog_generation_and_unknown_tokens_fail(self):
        first, row = self.catalog()
        self.auth('catalog_start')
        result = self.auth('entry_delete', catalog=first['catalog'], target=row['target'])
        self.assertEqual(result['error'], 'STALE_TARGET')
        header, row = self.catalog()
        self.app.store.generation += 1
        self.assertEqual(self.auth('catalog_get', catalog=header['catalog'], index=0)['error'], 'STALE_TARGET')
        self.app.store.generation -= 1
        self.assertEqual(self.auth('entry_delete', catalog=header['catalog'], target='00'*16)['error'], 'STALE_TARGET')

    def test_invalid_catalog_indices_and_extra_fields_are_rejected(self):
        header = self.auth('catalog_start')
        for index in (-1, 2, True, '0'):
            self.assertFalse(self.auth('catalog_get', catalog=header['catalog'], index=index)['ok'])
        self.assertFalse(self.auth('catalog_start', password='hidden')['ok'])

    def test_update_targets_app_selected_entry_without_local_selection(self):
        result, _, _ = self.begin('entry_update', index=1, changes={'password': 'Changed123!'})
        self.assertEqual(result['state'], 'pending')
        self.assertEqual(self.app.entry_index, 1)
        self.assertEqual(self.app.entries[1], SECOND)
        self.finish_write()
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [FIRST, dict(SECOND, password='Changed123!')])
        self.assertIsNone(self.protocol.management.catalog)

    def test_delete_requires_approval_and_verified_snapshot(self):
        result, _, _ = self.begin('entry_delete')
        self.assertEqual(result['state'], 'pending')
        self.assertEqual(len(self.app.entries), 2)
        self.assertEqual(self.app.remote_title, 'DELETE entry?')
        self.finish_write()
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [SECOND])
        self.assertEqual(self.app.notice_lines[0], 'Entry deleted')

    def test_rejecting_or_cancelling_delete_preserves_entries(self):
        self.begin('entry_delete')
        self.protocol.decide(False)
        self.assertEqual(self.poll()['state'], 'rejected')
        self.app.route('main')
        self.begin('entry_delete')
        self.assertEqual(self.poll(cancel=True)['state'], 'cancelled')
        self.assertEqual(self.app.entries, [FIRST, SECOND])

    def test_failed_delete_is_uncertain_and_locks(self):
        self.begin('entry_delete')
        self.app.store.save = lambda *args: (_ for _ in ()).throw(OSError('private failure'))
        self.protocol.decide(True)
        self.poll()
        self.protocol.commit()
        self.assertFalse(self.app.unlocked)
        self.assertEqual(self.protocol.pending['state'], 'uncertain')
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [FIRST, SECOND])
        self.assertNotIn('private failure', str(self.app.notice_lines))

    def test_review_can_show_username_before_fresh_approval(self):
        self.app.entries[0]['username'] = 'a'*40 + 'tail-user'
        self.begin('entry_delete')
        now = time.monotonic()
        self.app.tick(now, 0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'pending')
        self.app.tick(now, 0, None)
        self.app.tick(now, 1, None)
        self.app.tick(now, 0, 'click')
        self.assertEqual(self.app.remote_page, 1)
        self.app.tick(now, 0, 'click')
        self.assertEqual(self.app.remote_page, 2)
        lines = []
        self.app.hw.display.show = lambda rows: lines.extend(rows)
        self.app.render(now)
        self.assertIn('tail-user', ''.join(lines))
        self.assertNotIn(FIRST['password'], ''.join(lines))
        self.app.tick(now, 1, None)
        self.app.tick(now, 0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'saving')

    def test_countdown_starts_only_after_approval_and_emits_no_early_keys(self):
        self.begin(delay=5)
        self.assertEqual(self.app.hw.keyboard.reports, [])
        self.protocol.decide(True)
        self.assertEqual(self.poll()['state'], 'countdown')
        self.assertLessEqual(self.poll()['remaining'], 5)
        self.app.tick(self.app.remote_due - .01, 0, None)
        self.assertEqual(self.app.hw.keyboard.reports, [])
        self.app.tick(self.app.remote_due, 0, None)
        self.assertEqual(self.protocol.pending['state'], 'typing')
        now = self.app.remote_due
        for _ in range(300):
            now += .03
            self.app.tick(now, 0, None)
            if self.protocol.pending['state'] == 'typed':
                break
        self.assertEqual(self.poll()['state'], 'typed')
        self.assertEqual(self.app.hw.keyboard.reports[-1], (40,))
        self.assertEqual(self.app.hw.keyboard.reports.count((43,)), 1)
        self.assertNotIn(FIRST['password'], json.dumps(self.poll()))

    def test_all_typing_modes_keep_auto_enter(self):
        for mode in ('username', 'password', 'both'):
            self.app.route('main')
            self.begin(mode=mode, delay=0)
            self.protocol.decide(True)
            now = self.app.remote_due
            before = len(self.app.hw.keyboard.reports)
            for _ in range(300):
                self.app.tick(now, 0, None)
                now += .03
                if self.protocol.pending['state'] == 'typed':
                    break
            reports = self.app.hw.keyboard.reports[before:]
            self.assertEqual(reports[-1], (40,))
            self.assertEqual(reports.count((40,)), 1)
            self.assertEqual(reports.count((43,)), 1 if mode == 'both' else 0)

    def test_cancel_lock_and_disconnect_during_countdown_prevent_typing(self):
        for action in ('cancel', 'lock', 'disconnect', 'auto_lock'):
            if not self.app.unlocked:
                self.app.entries = [dict(FIRST), dict(SECOND)]
                self.app.unlocked = True
            self.app.route('main')
            self.app.last_activity = time.monotonic()
            self.protocol.port = None
            if self.protocol.challenge is None:
                self.exchange('hello')
            self.begin(delay=5)
            self.protocol.decide(True)
            if action == 'cancel':
                self.assertEqual(self.poll(cancel=True)['state'], 'cancelled')
            elif action == 'lock':
                self.app.lock()
            elif action == 'disconnect':
                self.protocol.port = types.SimpleNamespace(connected=False)
                self.protocol.poll(time.monotonic(), True)
            else:
                self.app.tick(self.app.last_activity + 121, 0, None)
            self.app.tick(time.monotonic() + 6, 0, None)
            self.assertEqual(self.app.hw.keyboard.reports, [])
            self.assertIsNone(self.app.remote_plan)

    def test_input_cancels_countdown_and_partial_typing_is_uncertain(self):
        self.begin(delay=0)
        self.protocol.decide(True)
        now = self.app.remote_due
        self.app.tick(now, 0, None)
        self.app.tick(now + .03, 0, None)
        self.assertTrue(self.app.hw.keyboard.reports)
        before = len(self.app.hw.keyboard.reports)
        self.app.tick(now + .04, 0, 'hold')
        self.assertEqual(self.poll()['state'], 'uncertain')
        self.assertFalse(self.app.sender.busy)
        self.app.tick(now + 2, 0, None)
        self.assertEqual(len(self.app.hw.keyboard.reports), before)

    def test_delay_mode_empty_fields_and_unsupported_layout_fail_before_prompt(self):
        for fields in ({'delay': -1}, {'delay': 31}, {'delay': True}, {'mode': 'dump'}):
            self.app.route('main')
            result, _, _ = self.begin(**fields)
            self.assertFalse(result['ok'])
        self.app.entries[0]['username'] = ''
        self.assertEqual(self.begin(mode='username')[0]['error'], 'EMPTY_FIELD')
        self.app.entries[0]['username'] = FIRST['username']
        self.app.entries[0]['password'] = 'ä'
        self.assertEqual(self.begin()[0]['error'], 'UNSUPPORTED_CHARACTER')
        self.app.settings['keyboard_layout'] = 'DE'
        self.assertEqual(self.begin()[0]['state'], 'pending')

    def test_busy_editor_is_not_interrupted_by_remote_actions(self):
        header, row = self.catalog()
        self.app.start_edit(False)
        self.assertEqual(self.auth('entry_delete', catalog=header['catalog'], target=row['target'])['error'], 'BUSY')
        self.assertEqual(self.app.state, 'edit_field')

    def test_replaying_completed_delete_cannot_delete_next_entry(self):
        _, header, row = self.begin('entry_delete')
        self.finish_write()
        result = self.auth('entry_delete', operation=self.operation_id, catalog=header['catalog'], target=row['target'])
        self.assertEqual(result['state'], 'saved')
        self.assertEqual(self.app.entries, [SECOND])

    def test_replaying_completed_type_never_types_again(self):
        _, header, row = self.begin(delay=0)
        self.protocol.decide(True)
        now = self.app.remote_due
        for _ in range(300):
            self.app.tick(now, 0, None)
            now += .03
            if self.protocol.pending['state'] == 'typed':
                break
        before = len(self.app.hw.keyboard.reports)
        result = self.auth('entry_type', operation=self.operation_id, catalog=header['catalog'], target=row['target'], mode='both', delay=0)
        self.assertEqual(result['state'], 'typed')
        self.assertEqual(len(self.app.hw.keyboard.reports), before)


if __name__ == '__main__':
    unittest.main()
