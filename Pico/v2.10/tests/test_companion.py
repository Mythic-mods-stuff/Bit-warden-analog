import json
from pathlib import Path
import runpy
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'firmware'))
from vault_app.companion import MAX_LINE, StatusProtocol


class Port:
    def __init__(self, write_size=64):
        self.connected = True
        self.incoming = b''
        self.outgoing = b''
        self.write_size = write_size

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, count):
        data, self.incoming = self.incoming[:count], self.incoming[count:]
        return data

    def write(self, value):
        data = value[:self.write_size]
        self.outgoing += data
        return len(data)


def request(kind='status', request_id=1):
    return json.dumps({'protocol': 2, 'id': request_id, 'type': kind}).encode() + b'\n'


class CompanionProtocolTests(unittest.TestCase):
    def setUp(self):
        self.port = Port()
        self.protocol = StatusProtocol(self.port, '2.5')
        self.now = 0

    def exchange(self, value, unlocked=False):
        self.port.incoming += value
        for _ in range(500):
            self.protocol.poll(self.now, unlocked)
            self.now += .02
            if b'\n' in self.port.outgoing:
                raw, self.port.outgoing = self.port.outgoing.split(b'\n', 1)
                return json.loads(raw)
        self.fail('No response')

    def test_hello_contains_only_public_information(self):
        reply = self.exchange(request('hello'))
        self.assertEqual(reply, {'protocol': 2, 'id': 1, 'ok': True, 'device': 'pico-vault',
                                 'firmware': '2.5', 'mode': 'normal', 'capabilities': ['status', 'pair', 'save', 'update', 'layout', 'save-progress', 'catalog', 'manage', 'hid-delay', 'long-fields', 'firefox-focus'], 'challenge': reply['challenge']})
        self.assertEqual(len(reply['challenge']), 64)

    def test_reports_locked_and_unlocked_without_credential_metadata(self):
        for state in (False, True):
            reply = self.exchange(request(), state)
            self.assertEqual(reply, {'protocol': 2, 'id': 1, 'ok': True,
                                     'vault': 'unlocked' if state else 'locked'})

    def test_unknown_commands_never_change_anything_or_export_data(self):
        for kind in ('unlock', 'RESET_LOCKOUT', 'dump', 'get_password', 'type', 'save', 'reset'):
            reply = self.exchange(request(kind), True)
            self.assertFalse(reply['ok'])
            self.assertEqual(reply['error'], 'UNSUPPORTED_REQUEST')
            self.assertEqual(set(reply), {'protocol', 'id', 'ok', 'error'})

    def test_malformed_requests_do_not_echo_input(self):
        for value in (b'not-json\n', b'[]\n', b'\xff\n', b'{"id":"secret"}\n',
                      b'{"protocol":2,"id":true,"type":"hello"}\n',
                      b'{"protocol":2,"id":1,"type":"status","password":"secret"}\n'):
            reply = self.exchange(value)
            self.assertEqual(reply['error'], 'BAD_REQUEST')
            self.assertNotIn('secret', json.dumps(reply))

    def test_protocol_version_is_checked(self):
        reply = self.exchange(b'{"protocol":1,"id":1,"type":"hello"}\n')
        self.assertEqual(reply['error'], 'UNSUPPORTED_PROTOCOL')

    def test_partial_requests_and_writes_are_supported(self):
        self.port.write_size = 3
        payload = request('hello')
        self.port.incoming = payload[:10]
        self.protocol.poll(0, False)
        self.assertEqual(self.port.outgoing, b'')
        self.assertEqual(self.exchange(payload[10:])['device'], 'pico-vault')

    def test_overlong_input_has_bounded_memory_and_resynchronizes(self):
        self.port.incoming = b'x' * (MAX_LINE + 64) + b'\n' + request()
        responses = []
        for index in range(600):
            self.protocol.poll(index * .02, False)
            self.assertLessEqual(len(self.protocol.rx), MAX_LINE + 64)
            self.assertLessEqual(len(self.protocol.tx), MAX_LINE)
            while b'\n' in self.port.outgoing:
                raw, self.port.outgoing = self.port.outgoing.split(b'\n', 1)
                responses.append(json.loads(raw))
        self.assertEqual(responses[0]['error'], 'REQUEST_TOO_LARGE')
        self.assertEqual(responses[-1]['vault'], 'locked')

    def test_poll_never_blocks_and_disconnect_discards_pending_data(self):
        self.assertEqual(self.port.timeout, 0)
        self.assertEqual(self.port.write_timeout, 0)
        self.protocol.rx = b'partial'
        self.protocol.tx = b'pending'
        self.port.connected = False
        self.protocol.poll(0, False)
        self.assertEqual(self.protocol.rx, b'')
        self.assertEqual(self.protocol.tx, b'')

    def test_transport_failure_does_not_escape_into_vault_loop(self):
        self.protocol.tx = b'pending'
        self.port.write = lambda data: (_ for _ in ()).throw(OSError('gone'))
        self.protocol.poll(0, True)
        self.assertEqual(self.protocol.tx, b'')
        StatusProtocol(None, '2.5').poll(0, False)

    def test_status_traffic_does_not_refresh_autolock(self):
        from test_vault import Hardware
        from vault_app.app import App
        app = App(Hardware())
        app.unlocked = True
        app.last_activity = 0
        for _ in range(5):
            self.assertEqual(self.exchange(request(), app.unlocked)['vault'], 'unlocked')
        self.assertEqual(app.last_activity, 0)
        app.tick(121, 0, None)
        self.assertEqual(self.exchange(request(), app.unlocked)['vault'], 'locked')

    def test_boot_profiles_keep_console_separate_from_companion(self):
        for maintenance in (False, True):
            events = []
            switch = types.SimpleNamespace(value=not maintenance, switch_to_input=lambda **kw: None, deinit=lambda: None)
            modules = {
                'board': types.SimpleNamespace(GP4=object()),
                'digitalio': types.SimpleNamespace(DigitalInOut=lambda pin: switch, Pull=types.SimpleNamespace(UP=object())),
                'storage': types.SimpleNamespace(disable_usb_drive=lambda: events.append('hide'),
                                                 remount=lambda *a, **kw: events.append('write')),
                'usb_cdc': types.SimpleNamespace(enable=lambda **kw: events.append(kw)),
                'usb_hid': types.SimpleNamespace(Device=types.SimpleNamespace(KEYBOARD=object()), enable=lambda devices: None),
            }
            with patch.dict(sys.modules, modules), patch('time.sleep'):
                runpy.run_path(str(Path(__file__).resolve().parents[1]/'firmware/boot.py'))
            self.assertIn({'console': maintenance, 'data': not maintenance}, events)
            self.assertEqual('hide' in events, not maintenance)


if __name__ == '__main__':
    unittest.main()
