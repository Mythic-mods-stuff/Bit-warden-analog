from dataclasses import dataclass
import threading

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
    def __init__(self, device, emit, opener=open_port):
        self.device = device
        self.emit = emit
        self.opener = opener
        self.stop = threading.Event()
        self.thread = None

    def start(self):
        self.thread = threading.Thread(target=self.run, name='pico-vault-status', daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()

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
                self.emit({'kind': 'error', 'message': 'No status reply. Install firmware v2.1 and reconnect in normal mode.'})
                return
            connected = True
            self.emit({'kind': 'connected', 'firmware': hello['firmware'], 'mode': hello['mode']})
            while not self.stop.is_set():
                try:
                    status = session.request('status')
                    self.emit({'kind': 'status', 'vault': status['vault']})
                except ResponseTimeout:
                    self.emit({'kind': 'waiting', 'message': 'Waiting for the Pico. It may be busy checking a PIN or saving.'})
                if self.stop.wait(1):
                    break
        except Cancelled:
            pass
        except PermissionError:
            self.emit({'kind': 'error', 'message': 'Serial access denied. Check your uucp group and sign in again.'})
        except ProtocolError as exc:
            self.emit({'kind': 'error', 'message': str(exc)})
        except Exception:
            self.emit({'kind': 'error', 'message': 'USB connection lost.' if connected else 'Cannot open the port. Check serial permissions and close other serial apps.'})
        finally:
            if port is not None:
                try:
                    port.close()
                except Exception:
                    pass
            self.emit({'kind': 'closed'})
