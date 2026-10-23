import hashlib
import hmac
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from test_vault import App, Hardware, PAYLOAD
from vault_app.companion import StatusProtocol, mac_message
from vault_app.pairing import Pairing
from vault_app import crypto
from vault_app.storage import Store

CLIENT = 'ab' * 16
KEY = 'cd' * 32
TICKET = 'ef' * 16
OPERATION = '12' * 16
ENTRY = {'site': 'Example account 1234567890123456', 'username': 'testuser', 'password': 'Test123!'}


class PairingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.app = App(Hardware())
        self.app.pairing = Pairing(str(self.root / 'pairing.json'))
        self.app.unlocked = True
        self.app.route('main')
        self.protocol = StatusProtocol(None, '2.4', self.app)
        self.app.companion = self.protocol
        self.request_id = 0
        self.counter = 0
        self.exchange('hello')
        self.key = bytes.fromhex(KEY)

    def exchange(self, kind, **fields):
        self.request_id += 1
        value = {'protocol': 2, 'id': self.request_id, 'type': kind}
        value.update(fields)
        self.protocol.handle(json.dumps(value).encode(), self.app.unlocked)
        return json.loads(self.protocol.tx)

    def auth(self, kind='save_begin', operation=OPERATION, entry=ENTRY, tamper=False):
        self.counter += 1
        body = {'op': kind, 'operation': operation}
        if kind == 'save_begin':
            body['entry'] = entry
        body = json.dumps(body)
        message = mac_message(b'request', self.protocol.challenge, self.counter, self.request_id + 1, body)
        tag = hmac.new(self.key, message, hashlib.sha256).hexdigest()
        if tamper:
            tag = '00' * 32
        response = self.exchange('auth', client=CLIENT, counter=self.counter, body=body, mac=tag)
        if not response['ok']:
            return response
        expected = hmac.new(self.key, mac_message(b'response', self.protocol.challenge, self.counter, self.request_id, response['body']), hashlib.sha256).hexdigest()
        self.assertEqual(response['mac'], expected)
        return json.loads(response['body'])

    def paired(self):
        self.app.pairing.save(CLIENT, KEY)

    def begin_pairing(self):
        self.app.action('pair_pc')
        return self.exchange('pair_begin', client=CLIENT, ticket=TICKET)

    def test_pairing_needs_unlocked_physical_window_and_matching_ticket(self):
        self.assertEqual(self.exchange('pair_begin', client=CLIENT, ticket=TICKET)['error'], 'PAIRING_CLOSED')
        self.app.unlocked = False
        self.assertEqual(self.exchange('pair_begin', client=CLIENT, ticket=TICKET)['error'], 'LOCKED')
        self.app.unlocked = True
        reply = self.begin_pairing()
        self.assertEqual(reply['state'], 'pending')
        self.assertEqual(reply['code'], self.app.remote_text)
        self.assertIsNone(self.app.pairing.read())
        self.assertNotIn('key', self.exchange('pair_poll', client=CLIENT, ticket=TICKET))
        self.assertEqual(self.exchange('pair_poll', client=CLIENT, ticket='00'*16)['error'], 'NOT_FOUND')
        self.protocol.decide(True)
        result = self.exchange('pair_poll', client=CLIENT, ticket=TICKET)
        self.assertEqual(result['state'], 'paired')
        self.assertEqual(self.app.pairing.read()['key'], result['key'])

    def test_pairing_rejection_and_expiry_never_store_key(self):
        self.begin_pairing()
        self.protocol.decide(False)
        self.assertIsNone(self.app.pairing.read())
        self.assertEqual(self.exchange('pair_poll', client=CLIENT, ticket=TICKET)['state'], 'rejected')
        self.app.route('main')
        self.begin_pairing()
        self.protocol.pending['expires'] = 0
        self.protocol.expire()
        self.assertIsNone(self.protocol.pending)
        self.assertIsNone(self.app.pairing.read())
        self.assertEqual(self.app.state, 'main')

    def test_persistence_corruption_fail_closed_and_revocation(self):
        self.paired()
        self.assertEqual(Pairing(self.app.pairing.path).key(CLIENT), self.key)
        self.app.pairing.forget()
        self.assertIsNone(self.app.pairing.read())
        Path(self.app.pairing.path).write_text('{')
        self.assertIsNone(self.app.pairing.read())
        with self.assertRaises(ValueError):
            self.app.pairing.key(CLIENT)

    def test_pairing_save_failure_never_claims_paired(self):
        self.begin_pairing()
        with patch('vault_app.pairing.os.rename', side_effect=OSError('dummy failure')):
            self.protocol.decide(True)
        self.assertEqual(self.protocol.pending['state'], 'failed')
        self.assertIsNone(self.app.pairing.read())

    def test_unpaired_or_bad_mac_never_prompts(self):
        self.assertEqual(self.auth()['error'], 'NOT_PAIRED')
        self.paired()
        self.assertEqual(self.auth(tamper=True)['error'], 'AUTH_FAILED')
        self.assertEqual(self.app.state, 'main')
        self.assertIsNone(self.protocol.pending)

    def test_replay_and_previous_session_requests_are_rejected(self):
        self.paired()
        body = json.dumps({'op': 'save_begin', 'operation': OPERATION, 'entry': ENTRY})
        message = mac_message(b'request', self.protocol.challenge, 1, self.request_id + 1, body)
        tag = hmac.new(self.key, message, hashlib.sha256).hexdigest()
        self.exchange('auth', client=CLIENT, counter=1, body=body, mac=tag)
        self.assertEqual(self.exchange('auth', client=CLIENT, counter=1, body=body, mac=tag)['error'], 'AUTH_FAILED')
        self.exchange('hello')
        self.assertEqual(self.exchange('auth', client=CLIENT, counter=1, body=body, mac=tag)['error'], 'AUTH_FAILED')

    def test_save_requires_fresh_approval_then_verified_encrypted_write(self):
        self.paired()
        material, keys = crypto.new_material('123456')
        self.app.material, self.app.keys = material, keys
        self.app.store = Store(str(self.root / 'sd'))
        self.assertEqual(self.auth()['state'], 'pending')
        self.assertEqual(self.app.entries, [])
        lines = []
        self.app.hw.display.show = lambda value: lines.extend(value)
        self.app.render(0)
        self.assertIn(ENTRY['site'][:20], lines)
        self.assertIn(ENTRY['site'][20:], lines)
        self.assertNotIn(ENTRY['password'], '\n'.join(lines))
        self.app.remote_choice = True
        self.app.input.raw = self.app.input.pressed = True
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.app.entries, [])
        self.app.input.raw = self.app.input.pressed = False
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.app.entries, [])
        self.app.tick(time.monotonic(), 0, None)
        self.app.tick(time.monotonic(), 0, 'click')
        self.assertEqual(self.auth('save_poll')['state'], 'saving')
        self.protocol.commit()
        self.assertEqual(self.auth('save_poll')['state'], 'saved')
        saved, _, _ = self.app.store.open('123456')
        self.assertEqual(saved['entries'], [ENTRY])
        for path in (self.root / 'sd').rglob('*.json'):
            self.assertNotIn(ENTRY['password'], path.read_text())

    def test_duplicate_operation_does_not_replace_pending_credential(self):
        self.paired()
        self.auth()
        changed = dict(ENTRY, password='different')
        self.assertEqual(self.auth(entry=changed)['state'], 'pending')
        self.assertEqual(self.protocol.pending['entry'], ENTRY)

    def test_locked_busy_duplicate_and_layout_checks(self):
        self.paired()
        self.app.unlocked = False
        self.assertEqual(self.auth()['error'], 'LOCKED')
        self.app.unlocked = True
        self.app.route('settings')
        self.assertEqual(self.auth()['error'], 'BUSY')
        self.app.route('main')
        self.app.entries = [ENTRY]
        self.assertEqual(self.auth()['error'], 'DUPLICATE')
        self.app.entries = []
        self.assertEqual(self.auth(entry=dict(ENTRY, password='ä'))['error'], 'UNSUPPORTED_CHARACTER')
        self.app.settings['keyboard_layout'] = 'DE'
        self.assertEqual(self.auth(entry=dict(ENTRY, password='ä'))['state'], 'pending')

    def test_reject_cancel_and_lock_remove_pending_plaintext(self):
        self.paired()
        self.auth()
        self.protocol.decide(False)
        self.assertNotIn('entry', self.protocol.pending)
        self.assertEqual(self.auth('save_poll')['state'], 'rejected')
        self.app.route('main')
        self.auth(operation='34'*16)
        self.assertEqual(self.auth('save_cancel', operation='34'*16)['state'], 'cancelled')
        self.assertNotIn('entry', self.protocol.pending)
        self.auth(operation='56'*16)
        self.app.lock()
        self.assertNotIn('entry', self.protocol.pending)
        self.assertEqual(self.auth('save_poll', operation='56'*16)['error'], 'LOCKED')

    def test_save_failure_is_uncertain_and_locks_vault(self):
        self.paired()
        self.auth()
        self.app.save_payload = lambda **kw: (_ for _ in ()).throw(OSError('dummy private error'))
        self.protocol.decide(True)
        self.protocol.commit()
        self.assertEqual(self.protocol.pending['state'], 'uncertain')
        self.assertNotIn('entry', self.protocol.pending)
        self.assertFalse(self.app.unlocked)
        self.assertNotIn('dummy private error', str(self.app.notice_lines))

    def test_status_traffic_does_not_extend_request_expiry_or_autolock(self):
        self.paired()
        self.app.last_activity = 0
        self.auth()
        expires = self.protocol.pending['expires']
        for _ in range(4):
            self.exchange('status')
        self.assertEqual(self.protocol.pending['expires'], expires)
        self.assertEqual(self.app.last_activity, 0)
        self.app.tick(121, 0, None)
        self.assertFalse(self.app.unlocked)
        self.assertNotIn('entry', self.protocol.pending)

    def test_serial_disconnect_cancels_pending_and_drops_session(self):
        self.paired()
        self.auth()
        import types
        self.protocol.port = types.SimpleNamespace(connected=False)
        self.protocol.poll(time.monotonic(), True)
        self.assertIsNone(self.protocol.pending)
        self.assertIsNone(self.protocol.challenge)
        self.assertEqual(self.app.entries, [])
        self.assertEqual(self.app.state, 'main')

    def test_timeout_removes_plaintext_and_does_not_save(self):
        self.paired()
        self.auth()
        self.protocol.pending['expires'] = 0
        self.protocol.expire()
        self.assertIsNone(self.protocol.pending)
        self.assertEqual(self.app.entries, [])
        self.assertEqual(self.app.state, 'main')

    def test_factory_reset_pairing_delete_failure_retains_reset_markers(self):
        from vault_app.reset import Reset
        from vault_app.auth import Attempts
        from vault_app.maintenance import MaintenanceConfig
        pico = self.root / 'pico'
        sd = self.root / 'reset-sd'
        pico.mkdir()
        sd.mkdir()
        self.app.hw.sd_root = sd
        self.app.reset = Reset(self.app.hw, str(pico), str(sd))
        self.app.attempts = Attempts(str(pico))
        self.app.maintenance = MaintenanceConfig(str(pico / 'maintenance.json'))
        with patch.object(self.app.pairing, 'forget', side_effect=OSError('dummy failure')):
            with self.assertRaises(OSError):
                self.app.full_reset()
        self.assertTrue(self.app.reset.pending())
        self.assertFalse(self.app.unlocked)
        self.assertFalse(hasattr(self.app, 'notice_return'))

    def test_missing_and_unsupported_fields_never_echo_secrets(self):
        self.paired()
        for entry in (dict(ENTRY, password=''), dict(ENTRY, username='test\n'), dict(ENTRY, site='x'*33), dict(ENTRY, secret='hidden')):
            response = self.auth(entry=entry)
            self.assertFalse(response['ok'])
            self.assertNotIn('hidden', str(response))
            self.assertIsNone(self.protocol.pending)


if __name__ == '__main__':
    unittest.main()
