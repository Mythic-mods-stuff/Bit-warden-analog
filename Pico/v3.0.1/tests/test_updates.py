import hashlib
import hmac
import json
from pathlib import Path
import sys
import time
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
import test_pairing as pairing_tests
from test_pairing import CLIENT, KEY, OPERATION
from vault_app import crypto
from vault_app.storage import Store

FIRST = {'site': 'Example account', 'username': 'first', 'password': 'First123!'}
SECOND = {'site': 'Other account', 'username': 'second', 'password': 'Second123!'}


class UpdateTests(unittest.TestCase):
    exchange = pairing_tests.PairingTests.exchange
    paired = pairing_tests.PairingTests.paired

    def setUp(self):
        pairing_tests.PairingTests.setUp(self)
        self.paired()
        self.app.store = Store(str(self.root / 'vault'))
        self.app.material, self.app.keys = crypto.new_material('123456')
        self.app.save_payload(entries=[dict(FIRST), dict(SECOND)])
        self.app.entry_index = 0
        self.app.route('detail')

    def auth(self, kind, operation=OPERATION, **fields):
        self.counter += 1
        body = json.dumps(dict(op=kind, operation=operation, **fields))
        tag = hmac.new(bytes.fromhex(KEY), self.message(b'request', body), hashlib.sha256).hexdigest()
        reply = self.exchange('auth', client=CLIENT, counter=self.counter, body=body, mac=tag)
        if not reply['ok']:
            return reply
        expected = hmac.new(bytes.fromhex(KEY), self.message(b'response', reply['body'], response=True), hashlib.sha256).hexdigest()
        self.assertEqual(reply['mac'], expected)
        return json.loads(reply['body'])

    def message(self, direction, body, response=False):
        from vault_app.companion import mac_message
        return mac_message(direction, self.protocol.challenge, self.counter, self.request_id if response else self.request_id + 1, body)

    def prepare(self, operation=OPERATION):
        self.app.action('update_pc')
        return self.auth('update_prepare', operation=operation)

    def begin(self, changes=None, operation=OPERATION):
        ready = self.prepare(operation)
        return self.auth('update_begin', operation=operation, ticket=ready['ticket'], changes={'password': 'New123!'} if changes is None else changes)

    def commit(self):
        self.protocol.decide(True)
        self.assertEqual(self.protocol.pending['state'], 'saving')
        self.assertEqual(self.auth('update_poll')['state'], 'saving')
        self.protocol.commit()

    def test_prepare_exposes_only_ticket_and_layout_after_physical_selection(self):
        self.assertEqual(self.auth('update_prepare')['error'], 'UPDATE_CLOSED')
        ready = self.prepare()
        self.assertEqual(set(ready), {'ok', 'state', 'ticket', 'layout'})
        self.assertEqual(ready['layout'], 'US')
        self.assertNotIn(FIRST['site'], str(ready))
        self.assertNotIn(FIRST['password'], str(ready))
        deadline = self.protocol.update_window['expires']
        self.assertEqual(self.auth('update_prepare'), ready)
        self.assertEqual(self.protocol.update_window['expires'], deadline)

    def test_password_only_preserves_username_site_and_other_entries(self):
        self.assertEqual(self.begin()['state'], 'pending')
        self.assertEqual(self.app.entries, [FIRST, SECOND])
        self.assertEqual(self.app.remote_title, 'Update password')
        self.commit()
        self.assertEqual(self.auth('update_poll')['state'], 'saved')
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [dict(FIRST, password='New123!'), SECOND])
        self.assertEqual(len(payload['entries']), 2)

    def test_explicit_empty_username_preserves_password(self):
        self.begin({'username': ''})
        self.assertEqual(self.app.remote_title, 'Update username')
        self.commit()
        self.assertEqual(self.app.entries[0], dict(FIRST, username=''))

    def test_both_fields_require_approval_and_are_named_on_lcd(self):
        self.begin({'username': 'new-user', 'password': 'New123!'})
        self.assertEqual(self.app.remote_title, 'Update user+password')
        self.assertEqual(self.app.remote_text, FIRST['site'])
        self.assertFalse(self.app.remote_choice)
        self.assertFalse(self.app.remote_armed)
        self.app.remote_choice = True
        self.app.input.raw = self.app.input.pressed = True
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'pending')
        self.app.input.raw = self.app.input.pressed = False
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'pending')
        self.app.tick(time.monotonic(), 0, None)
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.protocol.pending['state'], 'saving')
        self.assertEqual(self.app.entries[0], FIRST)

    def test_invalid_empty_or_unselected_fields_cannot_change_entry(self):
        for changes in ({}, {'password': ''}, {'site': 'Renamed'}, {'password': 'x'*513}, {'username': '\n'}, {'password': None}):
            self.app.route('detail')
            ready = self.prepare()
            result = self.auth('update_begin', ticket=ready['ticket'], changes=changes)
            self.assertFalse(result['ok'])
            self.assertEqual(self.app.entries[0], FIRST)
            self.assertIsNone(self.protocol.pending)

    def test_old_ticket_cannot_address_a_new_window_or_other_entry(self):
        old = self.prepare()
        self.protocol.cancel()
        self.app.entry_index = 1
        self.app.route('detail')
        current = self.prepare(operation='34'*16)
        self.assertNotEqual(old['ticket'], current['ticket'])
        result = self.auth('update_begin', ticket=old['ticket'], changes={'password': 'New123!'})
        self.assertEqual(result['error'], 'UPDATE_CLOSED')
        self.assertEqual(self.app.entries, [FIRST, SECOND])

    def test_generation_and_selection_changes_reject_target(self):
        ready = self.prepare()
        self.app.store.generation += 1
        self.assertEqual(self.auth('update_begin', ticket=ready['ticket'], changes={'password': 'New123!'})['error'], 'TARGET_CHANGED')
        self.app.store.generation -= 1
        self.app.entry_index = 1
        self.assertEqual(self.auth('update_begin', ticket=ready['ticket'], changes={'password': 'New123!'})['error'], 'TARGET_CHANGED')

    def test_duplicate_username_is_rejected_without_overwrite(self):
        self.app.entries[1] = dict(FIRST, username='collision')
        self.assertEqual(self.begin({'username': 'collision'})['error'], 'DUPLICATE')
        self.assertEqual(self.app.entries[0], FIRST)

    def test_full_vault_allows_update_without_adding_entry(self):
        self.app.entries = [dict(FIRST)] + [dict(SECOND, site='Account ' + str(i)) for i in range(23)]
        self.assertEqual(self.begin()['state'], 'pending')
        self.commit()
        self.assertEqual(len(self.app.entries), 24)
        self.assertEqual(self.app.entries[0]['password'], 'New123!')

    def test_rejection_cancel_and_expiry_discard_changes(self):
        self.begin()
        self.protocol.decide(False)
        self.assertEqual(self.auth('update_poll')['state'], 'rejected')
        self.assertNotIn('changes', self.protocol.pending)
        self.app.route('detail')
        self.begin()
        self.assertEqual(self.auth('update_cancel')['state'], 'cancelled')
        self.assertNotIn('changes', self.protocol.pending)
        self.app.route('detail')
        self.begin()
        self.protocol.pending['expires'] = 0
        self.protocol.expire()
        self.assertIsNone(self.protocol.pending)
        self.assertEqual(self.app.entries[0], FIRST)

    def test_cancel_after_prepare_closes_window_before_payload(self):
        self.prepare()
        self.assertEqual(self.auth('update_cancel')['state'], 'cancelled')
        self.assertIsNone(self.protocol.update_window)
        self.assertEqual(self.app.state, 'main')

    def test_lock_and_disconnect_cancel_before_commit(self):
        self.begin()
        self.protocol.decide(True)
        self.auth('update_poll')
        self.app.lock()
        self.protocol.commit()
        self.assertEqual(self.app.entries, [])
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [FIRST, SECOND])

    def test_commit_waits_until_authenticated_saving_reply_was_written(self):
        self.begin()
        self.protocol.decide(True)
        self.assertFalse(self.protocol.commit_after_reply)
        self.assertEqual(self.app.entries[0], FIRST)
        self.auth('update_poll')
        self.assertTrue(self.protocol.commit_after_reply)
        from test_companion import Port
        self.protocol.port = Port(write_size=3)
        self.protocol.poll(time.monotonic(), True)
        self.assertEqual(self.app.entries[0], FIRST)
        for _ in range(300):
            self.protocol.poll(time.monotonic(), True)
            if self.protocol.pending['state'] == 'saved':
                break
        self.assertEqual(self.protocol.pending['state'], 'saved')
        self.assertEqual(self.app.entries[0]['password'], 'New123!')

    def test_disconnect_before_saving_reply_cannot_write(self):
        self.begin()
        self.protocol.decide(True)
        self.auth('update_poll')
        self.protocol.port = types.SimpleNamespace(connected=False)
        self.protocol.poll(time.monotonic(), True)
        self.assertIsNone(self.protocol.pending)
        self.assertIsNone(self.protocol.update_window)
        self.assertEqual(self.app.entries[0], FIRST)

    def test_completed_save_remains_saved_if_cancellation_arrives_later(self):
        self.begin()
        self.commit()
        self.assertEqual(self.auth('update_cancel')['state'], 'saved')
        self.assertEqual(self.app.entries[0]['password'], 'New123!')

    def test_repeated_begin_after_save_cannot_replace_values(self):
        ready = self.prepare()
        self.auth('update_begin', ticket=ready['ticket'], changes={'password': 'New123!'})
        self.commit()
        result = self.auth('update_begin', ticket=ready['ticket'], changes={'password': 'Different123!'})
        self.assertEqual(result['state'], 'saved')
        self.assertEqual(self.app.entries[0]['password'], 'New123!')

    def test_autolock_also_closes_prepared_update_window(self):
        self.prepare()
        self.app.last_activity = 0
        self.app.tick(121, 0, None)
        self.assertFalse(self.app.unlocked)
        self.assertIsNone(self.protocol.update_window)
        self.assertEqual(self.auth('update_begin', ticket='00'*16, changes={'password': 'New123!'})['error'], 'LOCKED')

    def test_failed_update_locks_without_changing_saved_entry(self):
        self.begin()
        self.app.save_payload = lambda **fields: (_ for _ in ()).throw(OSError('private details'))
        self.protocol.decide(True)
        self.auth('update_poll')
        self.protocol.commit()
        self.assertEqual(self.protocol.pending['state'], 'uncertain')
        self.assertFalse(self.app.unlocked)
        self.assertNotIn('changes', self.protocol.pending)
        self.assertNotIn('private details', str(self.app.notice_lines))
        payload, _, _ = self.app.store.open('123456')
        self.assertEqual(payload['entries'], [FIRST, SECOND])

    def test_layout_query_is_authenticated_and_does_not_extend_activity(self):
        self.app.last_activity = 0
        self.assertEqual(self.auth('layout'), {'ok': True, 'state': 'ready', 'layout': 'US'})
        self.app.settings['keyboard_layout'] = 'DE'
        self.assertEqual(self.auth('layout')['layout'], 'DE')
        self.assertEqual(self.app.last_activity, 0)
        self.app.lock()
        self.assertEqual(self.auth('layout')['error'], 'LOCKED')


if __name__ == '__main__':
    unittest.main()
