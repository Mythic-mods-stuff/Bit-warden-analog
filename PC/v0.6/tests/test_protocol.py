import json
import os
from pathlib import Path
import pty
import select
import sys
import threading
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT / 'Pico/v2.6/firmware'))
from vault_companion.device import Connection, Device, discover
from vault_companion.protocol import Cancelled, ProtocolError, ResponseTimeout, Session, decode_response, encode_request
from vault_app.companion import StatusProtocol


class FirmwarePort:
    def __init__(self):
        self.connected = True
        self.incoming = b''
        self.outgoing = b''

    @property
    def in_waiting(self):
        return len(self.incoming)

    def read(self, size):
        value, self.incoming = self.incoming[:size], self.incoming[size:]
        return value

    def write(self, value):
        self.outgoing += value
        return len(value)


class Bridge:
    def __init__(self):
        self.port = FirmwarePort()
        self.protocol = StatusProtocol(self.port, '2.5')
        self.unlocked = False
        self.now = 0
        self.writes = []
        self.closed = False

    def write(self, value):
        self.writes.append(json.loads(value))
        self.port.incoming += value
        return len(value)

    def read(self, size):
        for _ in range(12):
            self.protocol.poll(self.now, self.unlocked)
            self.now += .02
        value, self.port.outgoing = self.port.outgoing[:size], self.port.outgoing[size:]
        return value

    def reset_input_buffer(self):
        pass

    def close(self):
        self.closed = True


class ProtocolTests(unittest.TestCase):
    def test_public_status_and_unsupported_request_types(self):
        self.assertEqual(json.loads(encode_request(1, 'status')), {'protocol': 2, 'id': 1, 'type': 'status'})
        for kind in ('unlock', 'reset', 'dump', 'save'):
            with self.assertRaises(ProtocolError):
                encode_request(1, kind)

    def test_client_and_firmware_complete_handshake_and_live_status(self):
        bridge = Bridge()
        session = Session(bridge, threading.Event())
        self.assertEqual(session.request('hello')['firmware'], '2.5')
        self.assertEqual(session.request('status')['vault'], 'locked')
        bridge.unlocked = True
        self.assertEqual(session.request('status')['vault'], 'unlocked')
        self.assertEqual([value['type'] for value in bridge.writes], ['hello', 'status', 'status'])

    def test_malformed_or_secret_bearing_responses_are_rejected_without_echo(self):
        samples = [b'not-json', b'[]', b'x'*1025,
                   b'{"protocol":2,"id":1,"ok":true,"vault":"locked","password":"secret"}',
                   b'{"protocol":2,"id":1,"ok":true,"vault":"secret"}',
                   b'{"protocol":1,"id":1,"ok":true,"vault":"locked"}']
        for raw in samples:
            with self.assertRaises(ProtocolError) as context:
                decode_response(raw, 1, 'status')
            self.assertNotIn('secret', str(context.exception))

    def test_stale_response_ids_are_ignored(self):
        raw = b'{"protocol":2,"id":2,"ok":true,"vault":"locked"}'
        self.assertIsNone(decode_response(raw, 3, 'status'))

    def test_cancellation_and_timeout(self):
        stop = threading.Event()
        stop.set()
        with self.assertRaises(Cancelled):
            Session(Bridge(), stop).request('hello')
        empty = types.SimpleNamespace(write=lambda value: len(value), read=lambda size: b'')
        with self.assertRaises(ResponseTimeout):
            Session(empty, threading.Event(), timeout=.01).request('hello')

    def test_partial_responses(self):
        bridge = Bridge()
        real_read = bridge.read
        bridge.read = lambda size: real_read(3)
        self.assertEqual(Session(bridge, threading.Event()).request('hello')['device'], 'pico-vault')

    def test_discovery_filters_and_handles_usb_names(self):
        def port(path, vid, product):
            return types.SimpleNamespace(device=path, vid=vid, product=product, serial_number='TEST')
        ports = [port('/dev/ttyACM2', 0x239a, 'Pico'), port('/dev/ttyUSB0', 123, 'Pico'),
                 port('/dev/ttyACM1', 0x239a, 'Pico 2 W'), port('/dev/ttyACM3', 0x239a, 'Other')]
        self.assertEqual([device.path for device in discover(ports)], ['/dev/ttyACM1', '/dev/ttyACM2'])

    def test_connection_worker_emits_status_and_closes_cleanly(self):
        bridge = Bridge()
        events = []
        connection = None
        def emit(event):
            events.append(event)
            if event['kind'] == 'status':
                connection.close()
        connection = Connection(Device('/dev/fake', 'TEST', 'Pico'), emit, opener=lambda path: bridge)
        connection.run()
        self.assertEqual([event['kind'] for event in events], ['connected', 'status', 'closed'])
        self.assertTrue(bridge.closed)

    def test_worker_sanitizes_unexpected_transport_errors(self):
        events = []
        connection = Connection(Device('/dev/fake', 'TEST', 'Pico'), events.append,
                                opener=lambda path: (_ for _ in ()).throw(OSError('secret raw data')))
        connection.run()
        self.assertEqual(events[0]['kind'], 'error')
        self.assertNotIn('secret', str(events))

    def test_real_pyserial_transport_over_temporary_pseudoterminal(self):
        import serial
        master, slave = pty.openpty()
        stop = threading.Event()
        state = {'unlocked': False}
        firmware_port = FirmwarePort()
        protocol = StatusProtocol(firmware_port, '2.5')
        def emulate():
            while not stop.is_set():
                readable, _, _ = select.select([master], [], [], .01)
                if readable:
                    try:
                        firmware_port.incoming += os.read(master, 128)
                    except OSError:
                        break
                import time
                protocol.poll(time.monotonic(), state['unlocked'])
                if firmware_port.outgoing:
                    os.write(master, firmware_port.outgoing)
                    firmware_port.outgoing = b''
        thread = threading.Thread(target=emulate, daemon=True)
        port = None
        try:
            port = serial.Serial(os.ttyname(slave), baudrate=115200, timeout=.05, write_timeout=.3, exclusive=True)
            thread.start()
            session = Session(port, threading.Event())
            self.assertEqual(session.request('hello')['device'], 'pico-vault')
            self.assertEqual(session.request('status')['vault'], 'locked')
            state['unlocked'] = True
            self.assertEqual(session.request('status')['vault'], 'unlocked')
        finally:
            stop.set()
            if thread.is_alive():
                thread.join(1)
            if port is not None:
                port.close()
            os.close(master)
            os.close(slave)


if __name__ == '__main__':
    unittest.main()
