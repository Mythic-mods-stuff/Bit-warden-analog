import json
import time
import unittest
from unittest.mock import patch

import test_saving as saving_tests
from vault_companion.protocol import ProtocolError, CAPABILITIES, decode_response

ENTRY = dict(saving_tests.ENTRY, folder='Work', favourite=True, sequence=['password', 'tab', 'username'])


class FeatureIntegrationTests(unittest.TestCase):
    setUp = saving_tests.SavingTests.setUp
    connect = saving_tests.SavingTests.connect

    def connected(self):
        bridge, connection, session = self.connect()
        bridge.protocol.firmware = '2.8'
        bridge.protocol.extended = True
        session.request('hello')
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        bridge.app.route('main')
        return bridge, connection, session

    def saved(self):
        bridge, connection, session = self.connected()
        connection.operation(session, 'save', ENTRY)
        bridge.app.route('main')
        connection.load_catalog(session)
        return bridge, connection, session, self.events[-1]['entries'][0]

    def test_metadata_roundtrip_remains_encrypted_and_no_password_download(self):
        bridge, connection, session, row = self.saved()
        self.assertEqual(row['folder'], 'Work')
        self.assertTrue(row['favourite'])
        self.assertEqual(row['sequence'], ENTRY['sequence'])
        self.assertNotIn('password', row)
        self.assertNotIn(ENTRY['password'], json.dumps(self.events))
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [ENTRY])
        for path in self.store.directory.iterdir():
            self.assertNotIn('Work', path.read_text())
            self.assertNotIn(ENTRY['password'], path.read_text())

    def test_rejected_metadata_update_does_not_change_entry(self):
        bridge, connection, session, row = self.saved()
        bridge.approve = False
        connection.operation(session, 'manage_update', dict(row, changes={'folder': 'Personal', 'favourite': False}))
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertEqual(bridge.app.entries[0], ENTRY)

    def test_custom_typing_exactly_uses_stored_steps(self):
        from vault_app.hid import SequencePlan, ENTER
        bridge, connection, session, row = self.saved()
        original = bridge.read
        def read(size):
            value = original(size)
            if bridge.app.state in ('remote_countdown', 'remote_typing', 'remote_focus'):
                bridge.app.tick(time.monotonic(), 0, None)
            return value
        bridge.read = read
        connection.operation(session, 'type', dict(row, mode='custom', delay=0))
        self.assertEqual(self.events[-1]['state'], 'typed')
        self.assertEqual(bridge.app.hw.keyboard.reports, list(SequencePlan(ENTRY, 'US')))
        self.assertNotIn(ENTER, bridge.app.hw.keyboard.reports)
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_lock_interrupts_pending_operation_and_preserves_uncertain_marker(self):
        bridge, connection, session, row = self.saved()
        def emit(event):
            self.events.append(event)
            if event['kind'] == 'operation' and event.get('stage') == 'approval':
                connection.submit('generate', {'length': 10, 'groups': ['lower']})
                connection.submit('lock')
        connection.emit = emit
        connection.operation(session, 'type', dict(row, mode='custom', delay=20))
        self.assertFalse(bridge.app.unlocked)
        self.assertEqual(bridge.app.entries, [])
        self.assertIsNone(bridge.app.keys)
        self.assertEqual(bridge.app.hw.keyboard.reports, [])
        self.assertTrue(connection.commands.empty())
        self.assertTrue(connection.outcomes.required('TEST'))
        self.assertTrue(any(event['kind'] == 'locked' for event in self.events))
        self.assertTrue(self.events[-1]['uncertain'])

    def test_lock_is_authenticated_and_requires_no_pin_or_fresh_approval(self):
        bridge, connection, session = self.connected()
        connection.submit('lock')
        connection.perform_lock(session)
        self.assertFalse(bridge.app.unlocked)
        self.assertEqual(self.events[-1], {'kind': 'locked'})
        self.assertFalse(connection.outcomes.required('TEST'))
        bridge.unlocked = False
        connection.perform_lock(session)
        self.assertEqual(self.events[-1], {'kind': 'locked'})

    def test_custom_sequence_rejects_firefox_assisted_mode_before_typing(self):
        from vault_app.browser_config import BrowserConfig
        bridge, connection, session, row = self.saved()
        bridge.app.browser_config = BrowserConfig(str(self.root / 'browser.json'))
        bridge.app.browser_config.save(True)
        connection.operation(session, 'type', dict(row, mode='custom', delay=0))
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertIn('Disable Firefox focus', self.events[-1]['message'])
        self.assertEqual(bridge.app.hw.keyboard.reports, [])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_new_handshake_accepts_only_known_complete_capabilities(self):
        reply = {'protocol': 2, 'id': 1, 'ok': True, 'device': 'pico-vault', 'firmware': '2.8', 'mode': 'normal', 'challenge': '11'*32, 'capabilities': CAPABILITIES + ['entry-options', 'remote-lock']}
        self.assertEqual(decode_response(json.dumps(reply).encode(), 1, 'hello')['firmware'], '2.8')
        reply['capabilities'].append('unknown')
        with self.assertRaises(ProtocolError):
            decode_response(json.dumps(reply).encode(), 1, 'hello')
