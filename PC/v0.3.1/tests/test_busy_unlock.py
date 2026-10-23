from pathlib import Path
import json
import os
import pty
import select
import threading
import time
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_protocol import Bridge
from vault_companion.device import Connection, Device
from vault_companion.pairing import PairStore
from vault_companion.protocol import Cancelled, ProtocolError, ResponseTimeout, Session


class Clock:
    def __init__(self):
        self.now = 0

    def monotonic(self):
        return self.now


class Stop:
    def __init__(self, clock):
        self.clock = clock
        self.stopped = False

    def is_set(self):
        return self.stopped

    def set(self):
        self.stopped = True

    def wait(self, delay):
        self.clock.now += delay
        return self.stopped


class BusyBridge(Bridge):
    def __init__(self, clock):
        super().__init__()
        self.clock = clock
        self.busy_until = 0
        self.busy_request = False
        self.drop = False

    def write(self, raw):
        if self.clock.now < self.busy_until:
            if self.busy_request:
                raise OSError('simulated busy receive buffer full')
            self.busy_request = True
        return super().write(raw)

    def read(self, size):
        self.clock.now += 0.5
        if self.drop:
            raise OSError('simulated USB removal')
        if self.clock.now < self.busy_until:
            return b''
        if self.busy_until:
            self.unlocked = True
        return super().read(size)


class BusyUnlockTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.stop = Stop(self.clock)
        self.bridge = BusyBridge(self.clock)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    def connection(self, emit):
        connection = Connection(Device('/dev/fake', 'TEST', 'Pico'), emit,
                                opener=lambda path: self.bridge,
                                pair_store=PairStore(Path(self.temporary.name) / 'pairing'))
        connection.stop = self.stop
        return connection

    def test_unlock_longer_than_multiple_timeouts_keeps_one_status_in_flight(self):
        events = []
        challenge = []
        connection = None
        def emit(event):
            events.append(event)
            if event['kind'] == 'connected':
                challenge.append(self.bridge.protocol.challenge)
            elif event['kind'] == 'status' and event['vault'] == 'locked':
                self.bridge.busy_until = self.clock.now + 20
            elif event['kind'] == 'status' and event['vault'] == 'unlocked':
                connection.close()
            elif event['kind'] == 'waiting' and len(events) > 12:
                connection.close()
        connection = self.connection(emit)
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            connection.run()
        self.assertIn({'kind': 'status', 'vault': 'unlocked'}, events)
        self.assertFalse(any(event['kind'] == 'error' for event in events))
        self.assertGreaterEqual(sum(event['kind'] == 'waiting' for event in events), 3)
        self.assertEqual([request['type'] for request in self.bridge.writes], ['hello', 'status', 'status'])
        self.assertEqual(self.bridge.protocol.challenge, challenge[0])
        self.assertTrue(self.bridge.closed)

    def test_timed_out_status_resumes_same_id_and_preserves_partial_frame(self):
        session = Session(self.bridge, self.stop, timeout=1)
        prefix = b'{"protocol":2,"id":1,'
        self.bridge.busy_until = 10
        real_read = self.bridge.read
        initial = [prefix]
        self.bridge.read = lambda size: initial.pop(0) if initial else real_read(size)
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            with self.assertRaises(ResponseTimeout):
                session.request('status')
            request_id = session.request_id
            self.assertEqual(len(self.bridge.writes), 1)
            self.assertEqual(session.buffer, prefix)
            self.clock.now = 10
            self.bridge.port.incoming = b''
            chunks = [b'"ok":true,"vault":"unlocked"}\n']
            def finish(size):
                self.clock.now += .1
                return chunks.pop(0) if chunks else b''
            self.bridge.read = finish
            response = session.request('status')
        self.assertEqual(response['vault'], 'unlocked')
        self.assertEqual(session.request_id, request_id)
        self.assertEqual(len(self.bridge.writes), 1)

    def test_pending_status_blocks_commands_until_reply_arrives(self):
        events = []
        connection = None
        operations = []
        def emit(event):
            events.append(event)
            if event['kind'] == 'status' and event['vault'] == 'locked':
                self.bridge.busy_until = self.clock.now + 12
            elif event['kind'] == 'waiting':
                if connection.commands.empty() and not operations:
                    connection.submit('ack')
                if len(events) > 12:
                    connection.close()
        connection = self.connection(emit)
        def operation(session, kind, entry):
            operations.append(kind)
            self.assertTrue(self.bridge.unlocked)
            self.assertEqual(events[-1], {'kind': 'status', 'vault': 'unlocked'})
            connection.close()
        connection.operation = operation
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            connection.run()
        self.assertEqual(operations, ['ack'])
        self.assertFalse(any(event['kind'] == 'error' for event in events))

    def test_user_disconnect_cancels_wait_without_reopening(self):
        events = []
        connection = None
        def emit(event):
            events.append(event)
            if event['kind'] == 'status':
                self.bridge.busy_until = self.clock.now + 30
            elif event['kind'] == 'waiting':
                connection.close()
        connection = self.connection(emit)
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            connection.run()
        self.assertEqual(events[-1]['kind'], 'closed')
        self.assertFalse(any(event['kind'] == 'error' for event in events))
        self.assertEqual(sum(request['type'] == 'hello' for request in self.bridge.writes), 1)

    def test_physical_disconnect_still_reports_lost_connection(self):
        events = []
        def emit(event):
            events.append(event)
            if event['kind'] == 'status':
                self.bridge.drop = True
        connection = self.connection(emit)
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            connection.run()
        self.assertTrue(any(event['kind'] == 'error' for event in events))
        self.assertEqual(events[-1]['kind'], 'closed')

    def test_non_status_requests_cannot_overtake_pending_status(self):
        session = Session(self.bridge, self.stop, timeout=1)
        self.bridge.busy_until = 20
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            with self.assertRaises(ResponseTimeout):
                session.request('status')
            with self.assertRaises(ProtocolError):
                session.request('hello')
        self.assertEqual(len(self.bridge.writes), 1)

    def test_real_serial_waits_for_delayed_firmware_without_resending(self):
        import serial
        from test_protocol import FirmwarePort, StatusProtocol
        master, slave = pty.openpty()
        stop = threading.Event()
        port = None
        firmware_port = FirmwarePort()
        protocol = StatusProtocol(firmware_port, '2.3')
        received = bytearray()
        def emulate():
            busy_until = 0
            delayed = False
            while not stop.is_set():
                ready, _, _ = select.select([master], [], [], .005)
                if ready:
                    try:
                        incoming = os.read(master, 128)
                    except OSError:
                        return
                    received.extend(incoming)
                    firmware_port.incoming += incoming
                    if not delayed and b'"type":"status"' in received:
                        delayed = True
                        busy_until = time.monotonic() + .25
                if time.monotonic() < busy_until:
                    continue
                protocol.poll(time.monotonic(), True)
                if firmware_port.outgoing:
                    os.write(master, firmware_port.outgoing)
                    firmware_port.outgoing = b''
        worker = threading.Thread(target=emulate, daemon=True)
        try:
            port = serial.Serial(os.ttyname(slave), baudrate=115200, timeout=.01, write_timeout=.3, exclusive=True)
            worker.start()
            session = Session(port, stop)
            session.request('hello')
            session.timeout = .04
            timeouts = 0
            response = None
            deadline = time.monotonic() + 3
            while response is None and time.monotonic() < deadline:
                try:
                    response = session.request('status')
                except ResponseTimeout:
                    timeouts += 1
            self.assertIsNotNone(response)
            self.assertEqual(response['vault'], 'unlocked')
            self.assertGreaterEqual(timeouts, 2)
            requests = [json.loads(raw) for raw in bytes(received).splitlines()]
            self.assertEqual([value['type'] for value in requests], ['hello', 'status'])
        finally:
            stop.set()
            if worker.ident is not None:
                worker.join(1)
            if port is not None:
                port.close()
            os.close(master)
            os.close(slave)

    def test_cancellation_stops_resuming_pending_status(self):
        session = Session(self.bridge, self.stop, timeout=1)
        self.bridge.busy_until = 20
        with patch('vault_companion.protocol.time.monotonic', self.clock.monotonic):
            with self.assertRaises(ResponseTimeout):
                session.request('status')
            self.stop.set()
            with self.assertRaises(Cancelled):
                session.request('status')
        self.assertEqual(len(self.bridge.writes), 1)


if __name__ == '__main__':
    unittest.main()
