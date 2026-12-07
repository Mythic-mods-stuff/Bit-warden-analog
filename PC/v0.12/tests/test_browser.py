import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import test_saving as saving_tests
from vault_companion.device import Connection
from vault_companion.protocol import ProtocolError, ResponseTimeout
from vault_companion.preferences import Preferences


class BrowserFlowTests(unittest.TestCase):
    setUp = saving_tests.SavingTests.setUp
    connect = saving_tests.SavingTests.connect

    def paired_entry(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        connection.operation(session, 'save', saving_tests.ENTRY)
        bridge.app.route('main')
        connection.load_catalog(session)
        event = self.events[-1]
        self.assertEqual(event['kind'], 'catalog')
        return bridge, connection, session, event['entries'][0]

    def test_catalog_lists_metadata_without_password_or_disk_cache(self):
        bridge, connection, session, entry = self.paired_entry()
        self.assertEqual(set(entry), {'catalog', 'target', 'site', 'username'})
        self.assertEqual(entry['site'], saving_tests.ENTRY['site'])
        self.assertEqual(entry['username'], saving_tests.ENTRY['username'])
        for event in self.events:
            self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(event))
        for file in self.store.directory.iterdir():
            self.assertNotIn(saving_tests.ENTRY['site'], file.read_text())
            self.assertNotIn(saving_tests.ENTRY['password'], file.read_text())

    def test_select_update_and_delete_use_correct_token(self):
        bridge, connection, session, entry = self.paired_entry()
        connection.operation(session, 'manage_update', {'catalog': entry['catalog'], 'target': entry['target'], 'changes': {'username': 'new-user'}})
        self.assertEqual(self.events[-1]['state'], 'saved')
        self.assertEqual(bridge.app.entries[0]['username'], 'new-user')
        connection.load_catalog(session)
        updated = self.events[-1]['entries'][0]
        connection.operation(session, 'delete', {'catalog': updated['catalog'], 'target': updated['target']})
        self.assertEqual(self.events[-1], {'kind': 'result', 'operation': 'delete', 'state': 'saved'})
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_rejected_delete_and_stale_selection_preserve_entry(self):
        bridge, connection, session, entry = self.paired_entry()
        bridge.approve = False
        connection.operation(session, 'delete', entry)
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertEqual(bridge.app.entries, [saving_tests.ENTRY])
        connection.load_catalog(session)
        connection.operation(session, 'delete', entry)
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_catalog_lock_mid_page_never_publishes_partial_results(self):
        bridge, connection, session, entry = self.paired_entry()
        self.events.clear()
        original = session.authenticated
        def lock(operation):
            value = original(operation)
            if operation['op'] == 'catalog_start':
                bridge.app.lock()
                bridge.unlocked = False
            return value
        session.authenticated = lock
        connection.load_catalog(session)
        self.assertEqual(self.events[-1]['kind'], 'catalog_error')
        self.assertFalse(any(event['kind'] == 'catalog' for event in self.events))

    def test_type_countdown_and_hid_do_not_export_passwords(self):
        bridge, connection, session, entry = self.paired_entry()
        original_read = bridge.read
        def tick(size):
            value = original_read(size)
            if bridge.app.state in ('remote_countdown', 'remote_typing'):
                bridge.app.tick(time.monotonic(), 0, None)
            return value
        bridge.read = tick
        self.events.clear()
        connection.operation(session, 'type', dict(entry, mode='both', delay=0))
        self.assertEqual(self.events[-1], {'kind': 'result', 'operation': 'type', 'state': 'typed'})
        self.assertEqual(bridge.app.hw.keyboard.reports[-1], (40,))
        self.assertEqual(bridge.app.hw.keyboard.reports.count((43,)), 1)
        self.assertFalse(connection.outcomes.required('TEST'))
        self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(self.events))
        for request in bridge.writes:
            if request['type'] == 'auth':
                body = json.loads(request['body'])
                if body['op'].startswith('entry_'):
                    self.assertNotIn(saving_tests.ENTRY['password'], request['body'])

    def test_typing_disconnect_never_retries_or_clears_intent(self):
        bridge, connection, session, entry = self.paired_entry()
        original = session.request
        polls = []
        def drop(kind, **fields):
            value = original(kind, **fields)
            if kind == 'auth' and json.loads(fields['body'])['op'] == 'entry_poll':
                polls.append(kind)
                raise ResponseTimeout()
            return value
        session.request = drop
        with self.assertRaises(ResponseTimeout):
            connection.operation(session, 'type', dict(entry, mode='password', delay=5))
        self.assertEqual(polls, ['auth'])
        self.assertEqual(bridge.app.hw.keyboard.reports, [])
        self.assertTrue(connection.outcomes.required('TEST'))
        self.assertTrue(self.events[-1]['uncertain'])

    def test_host_preferences_are_validated_private_and_roundtrip(self):
        preferences = Preferences(self.root / 'preferences')
        self.assertEqual(preferences.read(), 5)
        for delay in (0, 5, 30):
            preferences.save(delay)
            self.assertEqual(Preferences(preferences.directory).read(), delay)
        self.assertEqual(os.stat(preferences.path).st_mode & 0o777, 0o600)
        preferences.path.write_text('{')
        self.assertEqual(preferences.read(), 5)
        for delay in (-1, 31, True, '5'):
            with self.assertRaises(ValueError):
                preferences.save(delay)

    def test_bad_metadata_extra_password_field_is_rejected_after_mac(self):
        bridge, connection, session, entry = self.paired_entry()
        original = session.request
        def tamper(kind, **fields):
            result = original(kind, **fields)
            if kind == 'auth' and json.loads(fields['body'])['op'] == 'catalog_get':
                body = json.loads(result['body'])
                body['password'] = 'secret'
                result['body'] = json.dumps(body)
                from vault_companion.protocol import mac_message
                result['mac'] = hmac.new(bytes.fromhex(session.pair['key']), mac_message(b'response', session.challenge, session.counter, session.request_id, result['body']), hashlib.sha256).hexdigest()
            return result
        session.request = tamper
        header = session.authenticated({'op': 'catalog_start', 'operation': '11'*16})
        with self.assertRaises(ProtocolError) as error:
            session.authenticated({'op': 'catalog_get', 'operation': '11'*16, 'catalog': header['catalog'], 'index': 0})
        self.assertNotIn('secret', str(error.exception))


if __name__ == '__main__':
    unittest.main()
