from dataclasses import dataclass
import threading
import queue
import secrets
import time
from vault_companion.pairing import PairStore

from vault_companion.protocol import Cancelled, ProtocolError, ResponseTimeout, Session


@dataclass(frozen=True)
class Device:
    path: str
    serial_number: str
    description: str

    @property
    def label(self):
        return f'{self.description} · {self.path}'


def discover(ports=None):
    if ports is None:
        from serial.tools import list_ports
        ports = list_ports.comports()
    devices = []
    for port in ports:
        description = str(getattr(port, 'product', '') or getattr(port, 'description', '') or '')
        if getattr(port, 'vid', None) != 0x239A or 'pico' not in description.lower():
            continue
        devices.append(Device(str(port.device), str(getattr(port, 'serial_number', '') or ''), description))
    return sorted(devices, key=lambda device: device.path)


def open_port(path):
    import serial
    return serial.Serial(path, baudrate=115200, timeout=0.05, write_timeout=0.3, exclusive=True)


class Connection:
    def __init__(self, device, emit, opener=open_port, pair_store=None):
        self.device = device
        self.emit = emit
        self.opener = opener
        self.stop = threading.Event()
        self.thread = None
        self.commands = queue.Queue(maxsize=1)
        self.cancel_event = threading.Event()
        self.pair_store = pair_store if pair_store is not None else PairStore()

    def start(self):
        self.thread = threading.Thread(target=self.run, name='pico-vault-companion', daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()

    def submit(self, kind, entry=None):
        if self.stop.is_set() or kind not in ('pair', 'save'):
            return False
        try:
            self.cancel_event.clear()
            self.commands.put_nowait((kind, dict(entry) if entry is not None else None))
            return True
        except queue.Full:
            return False

    def cancel(self):
        self.cancel_event.set()

    def operation(self, session, kind, entry):
        if self.cancel_event.is_set():
            self.emit({'kind': 'result', 'operation': kind, 'state': 'cancelled'})
            return
        operation_id = secrets.token_hex(16)
        client = secrets.token_hex(16)
        ticket = secrets.token_hex(16)
        deadline = time.monotonic() + 65
        try:
            if kind == 'pair':
                value = session.request('pair_begin', client=client, ticket=ticket)
                self.emit({'kind': 'pair_code', 'code': value['code']})
            else:
                value = session.authenticated({'op': 'save_begin', 'operation': operation_id, 'entry': entry})
                self.emit({'kind': 'operation', 'message': 'Review the full account name on the Pico, then approve or reject.'})
            entry = None
            while value['state'] == 'pending':
                if self.stop.wait(.25):
                    raise Cancelled()
                cancel = self.cancel_event.is_set() or time.monotonic() >= deadline
                if kind == 'pair':
                    value = session.request('pair_cancel' if cancel else 'pair_poll', client=client, ticket=ticket)
                else:
                    value = session.authenticated({'op': 'save_cancel' if cancel else 'save_poll', 'operation': operation_id})
            state = value['state']
            if kind == 'pair' and state == 'paired':
                record = {'client': client, 'key': value['key']}
                self.pair_store.save(self.device.serial_number, record)
                session.pair = record
            self.emit({'kind': 'result', 'operation': kind, 'state': state})
        except ProtocolError as exc:
            self.emit({'kind': 'operation_error', 'message': str(exc) + (' Check the Pico before sending again.' if kind == 'save' else '')})
        except Cancelled:
            raise
        except Exception:
            self.emit({'kind': 'operation_error', 'message': 'Save outcome unknown. Check the Pico before sending again.' if kind == 'save' else 'Pairing not confirmed. Forget the PC on the Pico and pair again.'})
            raise

    def run(self):
        port = None
        connected = False
        try:
            port = self.opener(self.device.path)
            port.reset_input_buffer()
            session = Session(port, self.stop)
            hello = None
            for _ in range(3):
                try:
                    hello = session.request('hello')
                    break
                except ResponseTimeout:
                    if self.stop.wait(0.2):
                        raise Cancelled()
            if hello is None:
                self.emit({'kind': 'error', 'message': 'No status reply. Install firmware v2.2 and reconnect in normal mode.'})
                return
            session.pair = self.pair_store.load(self.device.serial_number)
            connected = True
            self.emit({'kind': 'connected', 'firmware': hello['firmware'], 'mode': hello['mode'], 'paired': session.pair is not None})
            while not self.stop.is_set():
                try:
                    command = self.commands.get_nowait()
                except queue.Empty:
                    command = None
                if command is not None:
                    kind, entry = command
                    command = None
                    self.operation(session, kind, entry)
                    entry = None
                try:
                    status = session.request('status')
                    self.emit({'kind': 'status', 'vault': status['vault']})
                except ResponseTimeout:
                    self.emit({'kind': 'waiting', 'message': 'Waiting for the Pico. It may be busy checking a PIN or saving.'})
                if self.stop.wait(.3):
                    break
        except Cancelled:
            pass
        except PermissionError:
            self.emit({'kind': 'error', 'message': 'Local access failed. Check pairing-file permissions and reconnect.' if connected else 'Serial access denied. Check your uucp group and sign in again.'})
        except ProtocolError as exc:
            self.emit({'kind': 'error', 'message': str(exc)})
        except Exception:
            self.emit({'kind': 'error', 'message': 'USB connection lost.' if connected else 'Cannot open the port. Check serial permissions and close other serial apps.'})
        finally:
            while not self.commands.empty():
                try:
                    self.commands.get_nowait()
                except queue.Empty:
                    break
            if port is not None:
                try:
                    port.close()
                except Exception:
                    pass
            self.emit({'kind': 'closed'})
