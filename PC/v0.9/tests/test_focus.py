import io
import json
import os
from pathlib import Path
import socket
import threading
import time
import unittest
from unittest.mock import patch

import test_browser as browser_tests
import test_saving as saving_tests
from vault_companion.focus_bridge import FocusBridge, FocusError
from vault_companion.protocol import Cancelled
from vault_app.browser_config import BrowserConfig
from vault_app.hid import OutputPlan


class FocusFlowTests(unittest.TestCase):
    setUp = browser_tests.BrowserFlowTests.setUp
    connect = browser_tests.BrowserFlowTests.connect
    paired_entry = browser_tests.BrowserFlowTests.paired_entry

    def setup_assisted(self):
        bridge, connection, session, entry = self.paired_entry()
        bridge.app.browser_config = BrowserConfig(str(self.root / 'browser.json'))
        bridge.app.browser_config.save(True)
        original = bridge.read
        def tick(size):
            value = original(size)
            if bridge.app.state in ('remote_countdown', 'remote_typing', 'remote_focus'):
                bridge.app.tick(time.monotonic(), 0, None)
            return value
        bridge.read = tick
        return bridge, connection, session, entry

    def test_long_generated_fields_fit_authenticated_transport_and_encrypted_save(self):
        bridge, connection, session = self.connect()
        bridge.app.settings['keyboard_layout'] = 'DE'
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        entry = {'site': 'Long test', 'username': 'ä'*512, 'password': 'Ü'*512}
        connection.operation(session, 'save', entry)
        self.assertEqual(self.events[-1]['state'], 'saved')
        payload, _, _ = bridge.app.store.open('123456')
        self.assertEqual(payload['entries'], [entry])
        connection.load_catalog(session)
        self.assertEqual(len(self.events[-1]['entries'][0]['username']), 512)
        self.assertNotIn(entry['password'], json.dumps(self.events))
        self.assertTrue(all(len(json.dumps(request, separators=(',', ':')).encode()) < 12288 for request in bridge.writes))

    def test_assisted_flow_uses_two_confirmations_no_tab_and_one_enter(self):
        bridge, connection, session, entry = self.setup_assisted()
        commands = []
        def focus(command, operation, lengths=None):
            commands.append(command)
            if command in ('username', 'password'):
                self.assertEqual(lengths['username'], len(saving_tests.ENTRY['username']))
            return True
        connection.focus.request = focus
        self.events.clear()
        connection.operation(session, 'type', dict(entry, mode='both', delay=0))
        self.assertEqual(self.events[-1]['state'], 'typed')
        self.assertIn('username', commands)
        self.assertIn('password', commands)
        self.assertNotIn((43,), bridge.app.hw.keyboard.reports)
        self.assertEqual(bridge.app.hw.keyboard.reports.count((40,)), 1)
        self.assertFalse(connection.outcomes.required('TEST'))
        self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(self.events))

    def test_missing_helper_fails_closed_before_any_hid(self):
        bridge, connection, session, entry = self.setup_assisted()
        connection.focus.request = lambda *args: (_ for _ in ()).throw(FocusError('Helper unavailable'))
        connection.operation(session, 'type', dict(entry, mode='both', delay=0))
        self.assertEqual(bridge.app.hw.keyboard.reports, [])
        self.assertEqual(self.events[-1]['kind'], 'operation_error')
        self.assertFalse(self.events[-1]['uncertain'])
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_helper_failure_before_password_never_types_password_or_enter(self):
        bridge, connection, session, entry = self.setup_assisted()
        def focus(command, operation, lengths=None):
            if command == 'password':
                raise FocusError('Password field not confirmed')
            return True
        connection.focus.request = focus
        connection.operation(session, 'type', dict(entry, mode='both', delay=0))
        self.assertEqual(bridge.app.hw.keyboard.reports, list(OutputPlan(saving_tests.ENTRY['username'], saving_tests.ENTRY['password'], 'username', 'US', enter=False)))
        self.assertTrue(self.events[-1]['uncertain'])
        self.assertTrue(connection.outcomes.required('TEST'))

    def test_cancel_while_helper_is_busy_does_not_send_focus_ack(self):
        bridge, connection, session, entry = self.setup_assisted()
        def focus(command, operation, lengths=None):
            connection.cancel()
            return True
        connection.focus.request = focus
        connection.operation(session, 'type', dict(entry, mode='both', delay=0))
        self.assertEqual(bridge.app.hw.keyboard.reports, [])
        self.assertEqual(self.events[-1]['state'], 'cancelled')
        self.assertFalse(any(request['type'] == 'auth' and json.loads(request['body'])['op'] == 'entry_focus' for request in bridge.writes))

    def test_private_unix_bridge_carries_commands_and_lengths_only(self):
        path = self.root / 'runtime' / 'focus.sock'
        bridge = FocusBridge(path)
        bridge.start()
        self.addCleanup(bridge.close)
        messages = []
        def native():
            client = socket.socket(socket.AF_UNIX)
            client.connect(str(path))
            with client, client.makefile('rb') as stream:
                for _ in range(2):
                    message = json.loads(stream.readline())
                    messages.append(message)
                    client.sendall(json.dumps({'id': message['id'], 'ok': True}).encode() + b'\n')
        thread = threading.Thread(target=native)
        thread.start()
        bridge.request('username', '11'*16, {'username': 8, 'password': 12})
        bridge.request('password', '11'*16, {'username': 8, 'password': 12})
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(path.parent).st_mode & 0o777, 0o700)
        self.assertEqual([message['command'] for message in messages], ['username', 'password'])
        self.assertTrue(all(set(message) == {'id', 'command', 'operation', 'lengths'} for message in messages))
        self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(messages))

    def test_wrong_bridge_reply_and_unsafe_path_are_rejected(self):
        path = self.root / 'runtime' / 'focus.sock'
        bridge = FocusBridge(path)
        bridge.start()
        self.addCleanup(bridge.close)
        def native():
            client = socket.socket(socket.AF_UNIX)
            client.connect(str(path))
            with client, client.makefile('rb') as stream:
                stream.readline()
                client.sendall(b'{"id":"wrong","ok":true}\n')
        thread = threading.Thread(target=native)
        thread.start()
        with self.assertRaises(FocusError):
            bridge.request('username', '11'*16)
        thread.join(2)
        bridge.close()
        path.write_text('keep')
        with self.assertRaises(FocusError):
            bridge.start()
        self.assertEqual(path.read_text(), 'keep')


    def test_native_messaging_framing_roundtrip_over_private_socket(self):
        import importlib.util
        import struct
        import types
        source = Path(__file__).resolve().parents[1] / 'firefox/native_host.py'
        spec = importlib.util.spec_from_file_location('vault_native_test', source)
        native = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(native)
        path = self.root / '.config/pico-vault-companion/focus-runtime/firefox.sock'
        bridge = FocusBridge(path)
        bridge.start()
        incoming = io.BytesIO()
        messages = []
        class BrowserOutput:
            def __init__(self):
                self.data = bytearray()
            def write(self, value):
                self.data.extend(value)
            def flush(self):
                size = struct.unpack('=I', self.data[:4])[0]
                message = json.loads(bytes(self.data[4:]))
                if size != len(self.data) - 4:
                    raise AssertionError('Incorrect native framing')
                messages.append(message)
                body = json.dumps({'id': message['id'], 'ok': True}).encode()
                incoming.seek(0)
                incoming.truncate()
                incoming.write(struct.pack('=I', len(body)) + body)
                incoming.seek(0)
                self.data.clear()
        fake = types.SimpleNamespace(argv=['native_host.py', '/dummy/manifest.json', 'pico-vault-focus@local'], stdin=types.SimpleNamespace(buffer=incoming), stdout=types.SimpleNamespace(buffer=BrowserOutput()))
        result = []
        with patch.object(native, 'sys', fake), patch.object(native.Path, 'home', return_value=self.root):
            thread = threading.Thread(target=lambda: result.append(native.main()))
            thread.start()
            try:
                self.assertTrue(bridge.request('username', '11'*16, {'username': 8, 'password': 12}))
            finally:
                bridge.close()
                thread.join(2)
        self.assertEqual(result, [0])
        self.assertEqual(messages[0]['command'], 'username')
        self.assertNotIn(saving_tests.ENTRY['password'], json.dumps(messages))


if __name__ == '__main__':
    unittest.main()
