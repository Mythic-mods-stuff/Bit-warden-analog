import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pico/v2.6/tests'))
from test_vault import App, Hardware
from vault_app import crypto
from vault_app.companion import StatusProtocol
from vault_app.pairing import Pairing
from vault_app.storage import Store
from test_protocol import Bridge
from vault_companion.device import Connection, Device
from vault_companion.pairing import PairStore
from vault_companion.protocol import ProtocolError, ResponseTimeout, Session

ENTRY = {'site': 'Demo', 'username': 'testuser', 'password': 'Test123!'}


class ApprovalBridge(Bridge):
    def __init__(self, root):
        super().__init__()
        self.app = App(Hardware())
        self.app.pairing = Pairing(str(root / 'pico-pairing.json'))
        self.app.store = Store(str(root / 'sd'))
        self.app.material, self.app.keys = crypto.new_material('123456')
        self.app.unlocked = True
        self.app.route('main')
        self.protocol = StatusProtocol(self.port, '2.5', self.app)
        self.app.companion = self.protocol
        self.unlocked = True
        self.approve = True

    def read(self, size):
        value = super().read(size)
        if self.protocol.pending is not None and self.protocol.pending['state'] == 'pending':
            self.protocol.decide(self.approve)
            if self.protocol.pending['kind'] == 'pair':
                self.app.route('main')
        return value


class SavingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.store = PairStore(self.root / 'host-pairing')
        self.events = []

    def connect(self):
        bridge = ApprovalBridge(self.root)
        connection = Connection(Device('/dev/fake', 'TEST', 'Pico'), self.events.append, pair_store=self.store)
        session = Session(bridge, threading.Event())
        session.request('hello')
        return bridge, connection, session

    def test_pair_then_save_end_to_end_and_remember_pair(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        self.assertEqual(self.events[-1], {'kind': 'result', 'operation': 'pair', 'state': 'paired'})
        pair = self.store.load('TEST')
        self.assertEqual(pair, bridge.app.pairing.read())
        self.assertEqual(os.stat(self.store.path('TEST')).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.store.directory).st_mode & 0o777, 0o700)
        connection.operation(session, 'save', ENTRY)
        self.assertEqual(self.events[-1]['state'], 'saved')
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [ENTRY])
        self.assertNotIn(ENTRY['password'], json.dumps(self.events))
        self.assertNotIn(ENTRY['password'], self.store.path('TEST').read_text())
        bridge.app.route('main')
        another = Session(bridge, threading.Event())
        another.request('hello')
        another.pair = self.store.load('TEST')
        with self.assertRaisesRegex(ProtocolError, 'already exist'):
            another.authenticated({'op': 'save_begin', 'operation': '11'*16, 'entry': ENTRY})

    def test_rejected_pairing_is_not_remembered(self):
        bridge, connection, session = self.connect()
        bridge.approve = False
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertIsNone(self.store.load('TEST'))
        self.assertIsNone(bridge.app.pairing.read())

    def test_changed_response_mac_cannot_report_success(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        original = session.request
        def tamper(kind, **fields):
            value = original(kind, **fields)
            if kind == 'auth':
                value['mac'] = '00'*32
            return value
        session.request = tamper
        with self.assertRaisesRegex(ProtocolError, 'authentication failed'):
            session.authenticated({'op': 'save_begin', 'operation': '11'*16, 'entry': ENTRY})

    def test_timeout_never_retries_save_submission(self):
        bridge, connection, session = self.connect()
        session.authenticated = lambda operation: (_ for _ in ()).throw(ResponseTimeout())
        with self.assertRaises(ResponseTimeout):
            connection.operation(session, 'save', ENTRY)
        self.assertIn('unknown', self.events[-1]['message'])
        self.assertNotIn(ENTRY['password'], str(self.events))
        self.assertEqual(len(bridge.writes), 1)

    def test_cancel_before_worker_starts_does_not_send(self):
        bridge, connection, session = self.connect()
        connection.cancel()
        connection.operation(session, 'save', ENTRY)
        self.assertEqual(self.events[-1]['state'], 'cancelled')
        self.assertEqual(len(bridge.writes), 1)

    def test_revocation_blocks_next_authenticated_request(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        bridge.app.pairing.forget()
        with self.assertRaisesRegex(ProtocolError, 'not paired'):
            session.authenticated({'op': 'save_begin', 'operation': '11'*16, 'entry': ENTRY})
        self.assertIsNone(bridge.protocol.pending.get('entry'))

    def test_saved_but_lost_reply_is_uncertain_without_duplicate_retry(self):
        bridge, connection, session = self.connect()
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        original = session.request
        calls = []
        def lose_reply(kind, **fields):
            value = original(kind, **fields)
            if kind == 'auth':
                calls.append(kind)
                if len(calls) == 3:
                    raise ResponseTimeout()
            return value
        session.request = lose_reply
        with self.assertRaises(ResponseTimeout):
            connection.operation(session, 'save', ENTRY)
        self.assertEqual(len(calls), 3)
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [ENTRY])
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertIn('unknown', self.events[-1]['message'])

    def test_pair_store_rejects_corruption_insecure_permissions_and_symlinks(self):
        pair = {'client': '11'*16, 'key': '22'*32}
        self.store.save('TEST', pair)
        path = self.store.path('TEST')
        os.chmod(path, 0o644)
        self.assertIsNone(self.store.load('TEST'))
        os.chmod(path, 0o600)
        path.write_text('{')
        self.assertIsNone(self.store.load('TEST'))
        path.unlink()
        other = self.root / 'other'
        other.write_text(json.dumps(pair))
        path.symlink_to(other)
        self.assertIsNone(self.store.load('TEST'))


if __name__ == '__main__':
    unittest.main()
