from dataclasses import dataclass
from vault_companion import backups
import threading
import queue
import secrets
import time
from vault_companion.errors import LocalDataError, local_message, connection_message
from vault_companion.pairing import PairStore
from vault_companion.outcomes import Outcomes
from vault_companion.generator import generate
from vault_companion.focus_bridge import FocusBridge, FocusError

from vault_companion.protocol import Cancelled, ProtocolError, ResponseTimeout, Session, RequestRejected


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


class RemoteLocked(Exception):
    pass


class Connection:
    def __init__(self, device, emit, opener=open_port, pair_store=None):
        self.device = device
        self.emit = emit
        self.opener = opener
        self.stop = threading.Event()
        self.thread = None
        self.commands = queue.Queue(maxsize=1)
        self.cancel_event = threading.Event()
        self.lock_event = threading.Event()
        self.pair_store = pair_store if pair_store is not None else PairStore()
        self.outcomes = Outcomes(self.pair_store)
        self.catalog_dirty = True
        self.focus = FocusBridge()

    def local_call(self, method, *args):
        try:
            return method(*args)
        except OSError as exc:
            raise LocalDataError(local_message(exc)) from None

    def start(self):
        self.thread = threading.Thread(target=self.run, name='pico-vault-companion', daemon=True)
        self.thread.start()

    def close(self):
        self.stop.set()

    def submit(self, kind, entry=None):
        if kind == 'lock':
            if self.stop.is_set():
                return False
            self.lock_event.set()
            return True
        if self.stop.is_set() or kind not in ('pair', 'save', 'update', 'generate', 'ack', 'catalog', 'manage_update', 'delete', 'type', 'backup', 'restore'):
            return False
        try:
            self.cancel_event.clear()
            self.commands.put_nowait((kind, dict(entry) if entry is not None else None))
            return True
        except queue.Full:
            return False

    def cancel(self):
        self.cancel_event.set()

    def perform_lock(self, session):
        self.lock_event.clear()
        if 'remote-lock' not in session.capabilities:
            raise ProtocolError('Remote lock requires firmware v2.8.')
        try:
            session.authenticated({'op': 'lock', 'operation': secrets.token_hex(16)})
        finally:
            self.focus.close()
            self.catalog_dirty = True
            while not self.commands.empty():
                try:
                    self.commands.get_nowait()
                except queue.Empty:
                    break
            self.emit({'kind': 'catalog_clear'})
        self.emit({'kind': 'locked'})

    def check_lock(self, session):
        if self.lock_event.is_set():
            self.perform_lock(session)
            raise RemoteLocked()

    def load_catalog(self, session):
        self.cancel_event.clear()
        self.emit({'kind': 'catalog_loading'})
        self.emit({'kind': 'catalog_clear'})
        self.catalog_dirty = False
        operation = secrets.token_hex(16)
        try:
            header = session.authenticated({'op': 'catalog_start', 'operation': operation})
            entries = []
            for index in range(header['count']):
                if self.stop.is_set():
                    raise Cancelled()
                if self.cancel_event.is_set():
                    self.emit({'kind': 'catalog_error', 'message': 'List refresh cancelled.'})
                    return
                self.check_lock(session)
                row = session.authenticated({'op': 'catalog_get', 'operation': operation, 'catalog': header['catalog'], 'index': index})
                entry = {'catalog': row['catalog'], 'target': row['target'], 'site': row['site'], 'username': row['username']}
                if 'folder' in row:
                    entry.update(folder=row['folder'], favourite=row['favourite'], sequence=row['sequence'])
                if 'typing_layout' in row:
                    entry.update(typing_layout=row['typing_layout'], typing_delay=row['typing_delay'])
                entries.append(entry)
            self.emit({'kind': 'catalog', 'entries': entries})
        except Cancelled:
            raise
        except RemoteLocked:
            return
        except ProtocolError as exc:
            self.emit({'kind': 'catalog_error', 'message': str(exc)})
        except ResponseTimeout:
            self.emit({'kind': 'catalog_error', 'message': 'Credential list unavailable while the Pico is busy. Refresh after it responds.'})

    def operation(self, session, kind, entry):
        if kind in ("backup", "restore"):
            return self.transfer_operation(session, kind, entry)
        if self.cancel_event.is_set():
            self.emit({'kind': 'result', 'operation': kind, 'state': 'cancelled'})
            return
        operation_id = secrets.token_hex(16)
        client = secrets.token_hex(16)
        ticket = secrets.token_hex(16)
        deadline = time.monotonic() + 420
        submitted = False
        began = False
        assisted = False
        try:
            self.check_lock(session)
            if kind == 'catalog':
                self.load_catalog(session)
                return
            if kind == 'ack':
                self.local_call(self.outcomes.clear, self.device.serial_number)
                self.emit({'kind': 'acknowledged'})
                return
            if kind == 'generate':
                layout = session.authenticated({'op': 'layout', 'operation': operation_id})['layout']
                value = generate(entry['length'], entry['groups'], layout)
                if self.stop.is_set():
                    raise Cancelled()
                if self.cancel_event.is_set():
                    self.emit({'kind': 'result', 'operation': kind, 'state': 'cancelled'})
                    return
                self.emit({'kind': 'generated', 'value': value, 'layout': layout})
                return
            if kind in ('save', 'update', 'manage_update', 'delete', 'type') and self.local_call(self.outcomes.required, self.device.serial_number):
                self.emit({'kind': 'operation_error', 'message': 'Check the previous action and acknowledge its result first.', 'uncertain': True})
                return
            if kind == 'pair':
                value = session.request('pair_begin', client=client, ticket=ticket)
                self.emit({'kind': 'pair_code', 'code': value['code']})
            else:
                if kind in ('manage_update', 'delete', 'type'):
                    request = {'op': {'manage_update': 'entry_update', 'delete': 'entry_delete', 'type': 'entry_type'}[kind],
                               'operation': operation_id, 'catalog': entry['catalog'], 'target': entry['target']}
                    if kind == 'manage_update':
                        request['changes'] = dict(entry['changes'])
                    elif kind == 'type':
                        request.update({'mode': entry['mode'], 'delay': entry['delay']})
                elif kind == 'update':
                    target = session.authenticated({'op': 'update_prepare', 'operation': operation_id})
                    request = {'op': 'update_begin', 'operation': operation_id, 'ticket': target['ticket'], 'changes': entry}
                else:
                    request = {'op': 'save_begin', 'operation': operation_id, 'entry': entry}
                if self.cancel_event.is_set():
                    if kind == 'update':
                        session.authenticated({'op': 'update_cancel', 'operation': operation_id})
                    self.emit({'kind': 'result', 'operation': kind, 'state': 'cancelled'})
                    return
                self.local_call(self.outcomes.mark, self.device.serial_number)
                submitted = True
                value = session.authenticated(request)
                request = None
                began = True
                self.emit({'kind': 'operation', 'stage': 'approval', 'message': 'Waiting for approval. Check the account and changed fields on the Pico.'})
            entry_delay = entry.get("delay", 0) if entry is not None else 0
            entry = None
            saving_shown = False
            while value['state'] in ('pending', 'saving', 'countdown', 'typing', 'focus'):
                self.check_lock(session)
                if value['state'] == 'focus':
                    try:
                        self.emit({'kind': 'operation', 'stage': 'focus', 'message': 'Firefox: confirming the ' + value['phase'] + ' field…'})
                        self.focus.request(value['phase'], operation_id, {'username': value['username_length'], 'password': value['password_length']})
                        if self.stop.is_set():
                            raise Cancelled()
                        if self.cancel_event.is_set():
                            result = session.authenticated({'op': 'entry_cancel', 'operation': operation_id})
                            if result['state'] in ('cancelled', 'rejected', 'typed'):
                                self.local_call(self.outcomes.clear, self.device.serial_number)
                            self.emit({'kind': 'result', 'operation': kind, 'state': result['state']})
                            return
                        session.authenticated({'op': 'entry_focus', 'operation': operation_id, 'ticket': value['ticket'], 'phase': value['phase']})
                        assisted = True
                    except FocusError as exc:
                        result = session.authenticated({'op': 'entry_cancel', 'operation': operation_id})
                        if result['state'] in ('cancelled', 'rejected'):
                            self.local_call(self.outcomes.clear, self.device.serial_number)
                            submitted = False
                        self.emit({'kind': 'operation_error', 'message': str(exc), 'uncertain': submitted})
                        return
                elif value['state'] == 'typing' and assisted:
                    try:
                        self.focus.request('check', operation_id)
                    except FocusError as exc:
                        result = session.authenticated({'op': 'entry_cancel', 'operation': operation_id})
                        if result['state'] == 'typed':
                            self.local_call(self.outcomes.clear, self.device.serial_number)
                            self.emit({'kind': 'result', 'operation': kind, 'state': 'typed'})
                            return
                        self.emit({'kind': 'operation_error', 'message': str(exc) + ' Typing stopped; check the page.', 'uncertain': True})
                        return
                if value['state'] == 'countdown':
                    self.emit({'kind': 'operation', 'stage': 'countdown', 'message': 'Typing in ' + str(value.get('remaining', entry_delay)) + ' seconds. Focus the login field now.'})
                elif value['state'] == 'typing':
                    self.emit({'kind': 'operation', 'stage': 'typing', 'message': 'Typing into the focused application…'})
                if value['state'] == 'saving' and not saving_shown:
                    self.emit({'kind': 'operation', 'stage': 'saving', 'message': 'Saving and verifying the encrypted entry on the Pico…'})
                    saving_shown = True
                if self.stop.wait(.25):
                    raise Cancelled()
                cancel = self.cancel_event.is_set() or time.monotonic() >= deadline
                if kind == 'pair':
                    value = session.request('pair_cancel' if cancel else 'pair_poll', client=client, ticket=ticket)
                else:
                    prefix = 'entry_' if kind in ('manage_update', 'delete', 'type') else 'update_' if kind == 'update' else 'save_'
                    value = session.authenticated({'op': prefix + ('cancel' if cancel else 'poll'), 'operation': operation_id})
            state = value['state']
            if assisted:
                try:
                    self.focus.request('finish', operation_id)
                except FocusError:
                    pass
            if kind == 'pair' and state == 'paired':
                record = {'client': client, 'key': value['key']}
                self.local_call(self.pair_store.save, self.device.serial_number, record)
                session.pair = record
            if kind in ('save', 'update', 'manage_update', 'delete', 'type') and state in ('saved', 'typed', 'rejected', 'cancelled'):
                self.local_call(self.outcomes.clear, self.device.serial_number)
            if kind in ('save', 'update', 'manage_update', 'delete') and state == 'saved':
                self.catalog_dirty = True
                self.emit({'kind': 'catalog_clear'})
            self.emit({'kind': 'result', 'operation': kind, 'state': state})
        except RemoteLocked:
            self.emit({'kind': 'operation_error', 'message': 'Pico locked. Check any action that was already approved before retrying.', 'uncertain': submitted})
        except ProtocolError as exc:
            if submitted and not began and isinstance(exc, RequestRejected):
                self.local_call(self.outcomes.clear, self.device.serial_number)
                submitted = False
            self.emit({'kind': 'operation_error', 'message': str(exc) + (' Check the Pico before sending again.' if submitted else ''), 'uncertain': submitted})
        except Cancelled:
            raise
        except LocalDataError as exc:
            self.emit({'kind': 'operation_error', 'message': str(exc) + (' Check the Pico before retrying.' if submitted else ' Nothing was sent.'), 'uncertain': submitted})
        except ResponseTimeout:
            self.emit({'kind': 'operation_error', 'message': 'The Pico did not reply in time.' + (' Outcome unknown; the action may have completed. Check the Pico and target before retrying.' if submitted else ' No action was confirmed; reconnect when the Pico is ready.'), 'uncertain': submitted})
            raise
        except (ValueError, RuntimeError):
            self.emit({'kind': 'operation_error', 'message': 'Generation failed. Check the length, character groups and layout.' if kind == 'generate' else 'An internal action error occurred. Check the Pico before retrying.', 'uncertain': submitted})
            if kind != 'generate':
                raise
        except Exception:
            self.emit({'kind': 'operation_error', 'message': 'Action outcome unknown. Check the Pico and focused application before retrying.' if submitted else 'The action could not start. Check the connection status; pairing has not been reset.', 'uncertain': submitted})
            raise

    def run(self):
        port = None
        connected = False
        phase = 'opening'
        try:
            port = self.opener(self.device.path)
            phase = 'handshake'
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
                self.emit({'kind': 'error', 'message': 'No firmware reply. Use the data port in normal mode; exit maintenance and close other serial apps.'})
                return
            phase = 'local'
            session.pair = self.local_call(self.pair_store.load, self.device.serial_number)
            connected = True
            phase = 'connected'
            self.emit({'kind': 'connected', 'firmware': hello['firmware'], 'mode': hello['mode'], 'paired': session.pair is not None, 'check_required': self.local_call(self.outcomes.required, self.device.serial_number), 'capabilities': session.capabilities})
            while not self.stop.is_set():
                if self.lock_event.is_set():
                    self.perform_lock(session)
                    continue
                try:
                    status = session.request('status')
                    self.emit({'kind': 'status', 'vault': status['vault']})
                    if status['vault'] == 'locked':
                        self.catalog_dirty = True
                except ResponseTimeout:
                    self.emit({'kind': 'catalog_clear'})
                    self.catalog_dirty = True
                    self.emit({'kind': 'waiting', 'message': 'Waiting for the Pico. It may be busy checking a PIN or saving.'})
                    if self.stop.wait(.3):
                        break
                    continue
                if self.stop.is_set():
                    break
                try:
                    command = self.commands.get_nowait()
                except queue.Empty:
                    command = None
                if command is not None:
                    kind, entry = command
                    command = None
                    self.operation(session, kind, entry)
                    entry = None
                elif status['vault'] == 'unlocked' and session.pair is not None and self.catalog_dirty:
                    self.load_catalog(session)
                if self.stop.wait(.3):
                    break
        except Cancelled:
            pass
        except ProtocolError as exc:
            self.emit({'kind': 'error', 'message': str(exc)})
        except ResponseTimeout:
            self.emit({'kind': 'error', 'message': 'The Pico stopped replying. Reconnect when it is ready; pending actions will not retry.'})
        except Exception as exc:
            self.emit({'kind': 'error', 'message': connection_message(exc, phase)})
        finally:
            self.focus.close()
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

    def transfer_operation(self, session, kind, entry):
        submitted = False
        operation = secrets.token_hex(16)
        timeout = session.timeout
        if kind == 'restore':
            session.timeout = 60
        try:
            if self.cancel_event.is_set():
                self.emit({'kind': 'transfer_done', 'operation': kind, 'state': 'cancelled'})
                return
            if 'backup-restore' not in session.capabilities:
                raise ProtocolError('Backup/restore requires firmware v2.9.')
            if kind == 'restore' and self.local_call(self.outcomes.required, self.device.serial_number):
                raise ProtocolError('Check the previous action and acknowledge it before restoring.')
            self.check_lock(session)
            if kind == 'restore':
                raw = self.local_call(backups.read, entry['path'])
                session.authenticated({'op': 'restore_begin', 'operation': operation, 'size': len(raw)})
                for offset in range(0, len(raw), 384):
                    if self.stop.is_set():
                        raise Cancelled()
                    if self.cancel_event.is_set():
                        session.authenticated({'op': 'transfer_cancel', 'operation': operation})
                        self.emit({'kind': 'transfer_done', 'operation': kind, 'state': 'cancelled'})
                        return
                    self.check_lock(session)
                    session.authenticated({'op': 'restore_chunk', 'operation': operation, 'offset': offset, 'data': raw[offset:offset + 384]})
                raw = None
                self.local_call(self.outcomes.mark, self.device.serial_number)
                submitted = True
                value = session.authenticated({'op': 'restore_commit', 'operation': operation})
                self.emit({'kind': 'catalog_clear'})
            else:
                value = session.authenticated({'op': 'backup_begin', 'operation': operation})
            deadline = time.monotonic() + 300
            self.emit({'kind': 'operation', 'stage': 'approval', 'message': 'On the Pico, approve replacing the vault and enter the backup PIN. Existing entries will be replaced.' if kind == 'restore' else 'Approve exporting an encrypted backup on the Pico.'})
            while value['state'] in ('pending', 'pin'):
                self.check_lock(session)
                if self.stop.wait(.25):
                    raise Cancelled()
                cancel = self.cancel_event.is_set() or time.monotonic() >= deadline
                value = session.authenticated({'op': 'transfer_cancel' if cancel else kind + '_poll', 'operation': operation})
            if kind == 'backup' and value['state'] == 'ready':
                size = value['size']
                raw = ''
                while len(raw) < size:
                    self.check_lock(session)
                    if self.stop.is_set():
                        raise Cancelled()
                    if self.cancel_event.is_set():
                        session.authenticated({'op': 'transfer_cancel', 'operation': operation})
                        self.emit({'kind': 'transfer_done', 'operation': kind, 'state': 'cancelled'})
                        return
                    part = session.authenticated({'op': 'backup_get', 'operation': operation, 'offset': len(raw)})
                    if part['size'] != size or len(raw) + len(part['data']) > size:
                        raise ProtocolError('Backup transfer size changed')
                    raw += part['data']
                self.local_call(backups.write, entry['path'], raw)
                session.authenticated({'op': 'transfer_cancel', 'operation': operation})
                self.emit({'kind': 'transfer_done', 'operation': kind, 'state': 'saved'})
                return
            if submitted and value['state'] in ('saved', 'cancelled', 'rejected'):
                self.local_call(self.outcomes.clear, self.device.serial_number)
                submitted = False
            if kind == 'restore' and value['state'] == 'saved':
                self.catalog_dirty = True
                self.emit({'kind': 'locked'})
            self.emit({'kind': 'transfer_done', 'operation': kind, 'state': value['state']})
        except Cancelled:
            raise
        except RemoteLocked:
            self.emit({'kind': 'operation_error', 'message': 'Pico locked. Check any approved restore before retrying.', 'uncertain': submitted})
        except Exception as exc:
            self.emit({'kind': 'operation_error', 'message': str(exc) if isinstance(exc, (ProtocolError, LocalDataError)) else 'Backup/restore could not complete. Check the Pico and backup file before retrying.', 'uncertain': submitted})
            if isinstance(exc, ResponseTimeout):
                raise
        finally:
            session.timeout = timeout
