import json
import struct
import time
from vault_app.crypto import random_bytes, hex_encode, hex_decode, hmac_sha256, constant_time_equal
from vault_app.pairing import valid_hex
from vault_app.management import Management, SCHEMAS
from vault_app.transfer import Transfer, SCHEMAS as TRANSFERS

PROTOCOL_VERSION = 2
MAX_LINE = 12288


def mac_message(direction, challenge, counter, request_id, body):
    return b'pico-vault-' + direction + b'-v2\x00' + hex_decode(challenge) + struct.pack('>II', counter, request_id) + body.encode('ascii')


class StatusProtocol:
    def __init__(self, port, firmware, controller=None):
        self.port = port
        self.firmware = firmware
        self.extended = firmware in ("2.8", "2.9", "2.10")
        self.v29 = firmware in ("2.9", "2.10")
        self.controller = controller
        self.rx = b''
        self.tx = b''
        self.discarding = False
        self.next_read = 0
        self.challenge = None
        self.counter = 0
        self.window_until = 0
        self.pending = None
        self.update_window = None
        self.commit_after_reply = False
        self.management = Management(self)
        self.transfer = Transfer(self)
        if port is not None:
            port.timeout = 0
            port.write_timeout = 0

    @classmethod
    def for_usb(cls, firmware, controller=None):
        try:
            import usb_cdc
            return cls(usb_cdc.data, firmware, controller)
        except Exception:
            return cls(None, firmware, controller)

    def reset_buffers(self):
        self.management.clear()
        self.rx = b''
        self.tx = b''
        self.discarding = False
        self.challenge = None
        self.counter = 0
        self.window_until = 0
        self.cancel()
        self.pending = None

    def cancel(self):
        self.window_until = 0
        self.update_window = None
        self.commit_after_reply = False
        if self.pending is not None:
            self.pending.pop('entry', None)
            self.pending.pop('changes', None)
            self.pending.pop('key', None)
            self.pending.pop('data', None)
            if self.pending['kind'] == 'type' and (self.pending['state'] == 'typing' or self.pending.get('started', False) and self.pending['state'] == 'focus'):
                self.pending['state'] = 'uncertain'
            elif self.pending['kind'] == 'pair' or (self.pending['kind'] in ('backup', 'restore') and self.pending['state'] in ('receiving', 'pin', 'ready')) or self.pending['state'] in ('pending', 'saving', 'countdown', 'focus'):
                self.pending['state'] = 'cancelled'

    def open_pairing(self):
        self.cancel()
        self.pending = None
        self.window_until = time.monotonic() + 60

    def open_update(self, target):
        self.cancel()
        self.pending = None
        self.update_window = {'ticket': hex_encode(random_bytes(16)), 'target': target,
                              'expires': time.monotonic() + 60, 'operation': None}

    def expire(self):
        if self.update_window is not None and time.monotonic() >= self.update_window['expires']:
            self.cancel()
            if self.controller is not None:
                self.controller.remote_ended()
        if self.pending is not None and time.monotonic() >= self.pending['expires']:
            self.cancel()
            self.pending = None
            if self.controller is not None:
                self.controller.remote_ended()
        elif self.window_until and time.monotonic() >= self.window_until:
            self.window_until = 0
            if self.controller is not None:
                self.controller.remote_ended()

    def reply(self, request_id, **fields):
        response = {'protocol': PROTOCOL_VERSION, 'id': request_id}
        response.update(fields)
        self.tx = json.dumps(response).encode('ascii') + b'\n'

    def decide(self, approve):
        item = self.pending
        if item is None or item['state'] != 'pending':
            return
        if self.controller is not None and item.get('kind') in ('backup', 'restore') and time.monotonic() < item['expires']:
            self.transfer.decide(approve)
            return
        if self.controller is None or not self.controller.unlocked or time.monotonic() >= item['expires']:
            self.cancel()
            return
        if not approve:
            item['state'] = 'rejected'
            item.pop('entry', None)
            item.pop('changes', None)
            self.update_window = None
            return
        if item['kind'] == 'type':
            try:
                self.controller.start_remote_typing(item['target'], item['mode'], item['delay'])
                item['state'] = 'countdown'
                item['expires'] = time.monotonic() + 300
            except Exception:
                item['state'] = 'cancelled'
                self.controller.remote_ended()
        elif item['kind'] == 'pair':
            try:
                key = hex_encode(random_bytes(32))
                self.controller.pairing.save(item['client'], key)
                item['key'] = key
                item['state'] = 'paired'
            except Exception:
                item['state'] = 'failed'
        else:
            item['state'] = 'saving'
            self.controller.remote_saving()

    def commit(self):
        item = self.pending
        self.commit_after_reply = False
        if item is None or item['state'] != 'saving':
            return
        if not self.controller.unlocked or time.monotonic() >= item['expires']:
            self.cancel()
            self.controller.remote_ended()
            return
        item['state'] = 'uncertain'
        try:
            if item['kind'] == 'delete':
                self.controller.delete_remote(item['target'])
            elif item['kind'] in ('update', 'manage_update'):
                changes = item.pop('changes')
                self.controller.save_update(changes, item['target'])
            else:
                entry = item.pop('entry')
                self.controller.save_remote(entry)
            item['state'] = 'saved'
            self.update_window = None
            self.controller.remote_saved()
        except Exception:
            item.pop('entry', None)
            item.pop('changes', None)
            self.controller.remote_save_failed()
            item['state'] = 'uncertain'

    def pair_request(self, request, unlocked):
        if set(request) != {'protocol', 'id', 'type', 'client', 'ticket'}:
            raise ValueError('BAD_REQUEST')
        client, ticket = request['client'], request['ticket']
        if not valid_hex(client, 32) or not valid_hex(ticket, 32):
            raise ValueError('BAD_REQUEST')
        if self.controller is None or not unlocked:
            raise ValueError('LOCKED')
        if request['type'] == 'pair_begin':
            if not self.window_until or time.monotonic() >= self.window_until or self.controller.state != 'pair_wait':
                raise ValueError('PAIRING_CLOSED')
            if self.controller.pairing.read() is not None:
                raise ValueError('ALREADY_PAIRED')
            code = str(int.from_bytes(random_bytes(4), 'big') % 1000000)
            code = '0' * (6 - len(code)) + code
            self.window_until = 0
            self.pending = {'kind': 'pair', 'client': client, 'ticket': ticket, 'code': code,
                            'state': 'pending', 'expires': time.monotonic() + 60}
            self.controller.show_remote('Pair this computer?', code)
            return {'state': 'pending', 'code': code}
        item = self.pending
        if item is None or item['kind'] != 'pair' or item['client'] != client or item['ticket'] != ticket:
            raise ValueError('NOT_FOUND')
        if request['type'] == 'pair_cancel':
            self.cancel()
            self.controller.remote_ended()
        result = {'state': item['state']}
        if item['state'] == 'paired' and 'key' in item:
            result['key'] = item['key']
        return result

    def authenticated(self, request, unlocked):
        if set(request) != {'protocol', 'id', 'type', 'client', 'counter', 'body', 'mac'}:
            raise ValueError('BAD_REQUEST')
        if self.challenge is None or self.controller is None:
            raise ValueError('HELLO_REQUIRED')
        if not valid_hex(request['client'], 32) or not valid_hex(request['mac'], 64):
            raise ValueError('AUTH_FAILED')
        counter, body = request['counter'], request['body']
        if type(counter) is not int or not self.counter < counter <= 2147483647 or not isinstance(body, str) or len(body) > 8192:
            raise ValueError('AUTH_FAILED')
        key = self.controller.pairing.key(request['client'])
        expected = hmac_sha256(key, mac_message(b'request', self.challenge, counter, request['id'], body))
        if not constant_time_equal(expected, hex_decode(request['mac'])):
            raise ValueError('AUTH_FAILED')
        self.counter = counter
        try:
            operation = json.loads(body)
            if not isinstance(operation, dict) or not valid_hex(operation.get('operation'), 32):
                raise ValueError('BAD_REQUEST')
            kind = operation.get('op')
            expected_fields = {'op', 'operation'}
            if self.v29 and kind in TRANSFERS:
                expected_fields.update(TRANSFERS[kind])
            elif kind in SCHEMAS:
                expected_fields.update(SCHEMAS[kind])
            elif kind == 'save_begin':
                expected_fields.add('entry')
            elif kind == 'update_begin':
                expected_fields.update(('ticket', 'changes'))
            if set(operation) != expected_fields or (kind not in SCHEMAS and kind not in ('save_begin', 'save_poll', 'save_cancel', 'update_prepare', 'update_begin', 'update_poll', 'update_cancel', 'layout') and not (self.extended and kind == 'lock') and not (self.v29 and kind in TRANSFERS)):
                raise ValueError('UNSUPPORTED_REQUEST')
            if kind == 'lock' and self.extended:
                self.controller.lock()
                result = {'state': 'locked'}
            elif self.v29 and kind in TRANSFERS:
                result = self.transfer.handle(operation)
            elif not unlocked or not self.controller.unlocked:
                raise ValueError('LOCKED')
            elif kind in SCHEMAS:
                result = self.management.handle(operation)
            elif kind == 'layout':
                result = {'state': 'ready', 'layout': self.controller.settings['keyboard_layout']}
            else:
                result = self.save_request(operation)
            result['ok'] = True
            if result.get('state') == 'saving':
                self.commit_after_reply = True
        except Exception as exc:
            result = {'ok': False, 'error': safe_error(exc)}
        result_body = json.dumps(result)
        tag = hex_encode(hmac_sha256(key, mac_message(b'response', self.challenge, counter, request['id'], result_body)))
        self.reply(request['id'], ok=True, body=result_body, mac=tag)

    def save_request(self, operation):
        kind, operation_id = operation['op'], operation['operation']
        if kind.startswith('update_'):
            return self.update_request(operation)
        item = self.pending
        if kind == 'save_begin':
            if item is not None and item['kind'] == 'save' and item['operation'] == operation_id:
                return {'state': item['state']}
            if self.controller.state != 'main':
                raise ValueError('BUSY')
            self.controller.validate_remote(operation['entry'])
            self.pending = {'kind': 'save', 'operation': operation_id, 'entry': dict(operation['entry']),
                            'state': 'pending', 'expires': time.monotonic() + 60}
            self.controller.show_remote('Save from paired PC?', operation['entry']['site'])
            return {'state': 'pending'}
        if item is None or item['kind'] != 'save' or item['operation'] != operation_id:
            raise ValueError('NOT_FOUND')
        if kind == 'save_cancel' and item['state'] in ('pending', 'saving'):
            self.cancel()
            self.controller.remote_ended()
        return {'state': item['state']}

    def update_request(self, operation):
        kind, operation_id = operation['op'], operation['operation']
        item = self.pending
        if kind in ('update_poll', 'update_cancel'):
            if kind == 'update_cancel' and (item is None or item['kind'] != 'update') and self.update_window is not None and self.update_window['operation'] == operation_id:
                self.cancel()
                self.controller.remote_ended()
                return {'state': 'cancelled'}
            if item is None or item['kind'] != 'update' or item['operation'] != operation_id:
                raise ValueError('NOT_FOUND')
            if kind == 'update_cancel' and item['state'] in ('pending', 'saving'):
                self.cancel()
                self.controller.remote_ended()
            return {'state': item['state']}
        if kind == 'update_begin' and item is not None and item['kind'] == 'update' and item['operation'] == operation_id:
            if operation['ticket'] != item['ticket']:
                raise ValueError('UPDATE_CLOSED')
            return {'state': item['state']}
        window = self.update_window
        if window is None or time.monotonic() >= window['expires'] or self.controller.state != 'update_wait':
            raise ValueError('UPDATE_CLOSED')
        if kind == 'update_prepare':
            if window['operation'] not in (None, operation_id):
                raise ValueError('BUSY')
            window['operation'] = operation_id
            return {'state': 'ready', 'ticket': window['ticket'], 'layout': self.controller.settings['keyboard_layout']}
        if not valid_hex(operation['ticket'], 32) or operation['ticket'] != window['ticket'] or window['operation'] != operation_id:
            raise ValueError('UPDATE_CLOSED')
        changes = operation['changes']
        self.controller.validate_update(changes, window['target'])
        self.pending = {'kind': 'update', 'operation': operation_id, 'ticket': window['ticket'],
                        'changes': dict(changes), 'target': window['target'], 'state': 'pending',
                        'expires': window['expires']}
        title = 'Update user+password' if len(changes) == 2 else 'Update ' + ('username' if 'username' in changes else 'password')
        self.controller.show_remote(title, self.controller.entries[window['target'][0]]['site'])
        return {'state': 'pending'}

    def handle(self, raw, unlocked):
        request_id = None
        try:
            self.expire()
            request = json.loads(raw.decode('ascii'))
            if not isinstance(request, dict) or type(request.get('id')) is not int or not 1 <= request['id'] <= 2147483647:
                raise ValueError('BAD_REQUEST')
            request_id = request['id']
            if type(request.get('protocol')) is not int or request['protocol'] != PROTOCOL_VERSION:
                raise ValueError('UNSUPPORTED_PROTOCOL')
            kind = request.get('type')
            if kind in ('hello', 'status'):
                if set(request) != {'protocol', 'id', 'type'}:
                    raise ValueError('BAD_REQUEST')
                if kind == 'hello':
                    self.reset_buffers()
                    self.challenge = hex_encode(random_bytes(32))
                    if self.controller is not None:
                        self.controller.remote_ended()
                    self.reply(request_id, ok=True, device='pico-vault', firmware=self.firmware,
                               mode='normal', capabilities=['status', 'pair', 'save', 'update', 'layout', 'save-progress', 'catalog', 'manage', 'hid-delay', 'long-fields', 'firefox-focus'] + (['entry-options', 'remote-lock'] if self.extended else []) + (['backup-restore', 'typing-profiles', 'sequence-waits'] if self.v29 else []), challenge=self.challenge)
                else:
                    self.reply(request_id, ok=True, vault='unlocked' if unlocked else 'locked')
            elif kind in ('pair_begin', 'pair_poll', 'pair_cancel'):
                self.reply(request_id, ok=True, **self.pair_request(request, unlocked))
            elif kind == 'auth':
                self.authenticated(request, unlocked)
            else:
                raise ValueError('UNSUPPORTED_REQUEST')
        except Exception as exc:
            error = safe_error(exc)
            self.reply(request_id, ok=False, error='BAD_REQUEST' if error == 'ACTION_FAILED' else error)

    def poll(self, now, unlocked):
        self.expire()
        if self.port is None:
            return
        try:
            if not self.port.connected:
                self.reset_buffers()
                if self.controller is not None:
                    self.controller.remote_ended()
                return
            if self.commit_after_reply and not self.tx:
                self.commit()
            if self.tx:
                written = self.port.write(self.tx[:64])
                if written:
                    self.tx = self.tx[written:]
                return
            if now < self.next_read:
                return
            if b'\n' not in self.rx:
                count = min(self.port.in_waiting, 64)
                if count:
                    self.rx += self.port.read(count) or b''
            if self.discarding:
                if b'\n' in self.rx:
                    self.rx = self.rx.split(b'\n', 1)[1]
                    self.discarding = False
                else:
                    self.rx = b''
                return
            if b'\n' in self.rx:
                raw, self.rx = self.rx.split(b'\n', 1)
                self.next_read = now + 0.1
                if len(raw) > MAX_LINE:
                    self.reply(None, ok=False, error='REQUEST_TOO_LARGE')
                else:
                    self.handle(raw, unlocked)
            elif len(self.rx) > MAX_LINE:
                self.rx = b''
                self.discarding = True
                self.next_read = now + 0.1
                self.reply(None, ok=False, error='REQUEST_TOO_LARGE')
        except Exception:
            self.reset_buffers()
            if self.controller is not None:
                self.controller.remote_ended()


def safe_error(exc):
    if isinstance(exc, MemoryError):
        return "LOW_MEMORY"
    if isinstance(exc, OSError):
        return "IO_FAILED"
    value = exc.args[0] if exc.args else ''
    allowed = ('BAD_REQUEST', 'LOCKED', 'PAIRING_CLOSED', 'ALREADY_PAIRED', 'NOT_FOUND', 'AUTH_FAILED',
               'HELLO_REQUIRED', 'NOT_PAIRED', 'BUSY', 'DUPLICATE', 'VAULT_FULL', 'UNSUPPORTED_CHARACTER',
               'UNSUPPORTED_PROTOCOL', 'UNSUPPORTED_REQUEST', 'UPDATE_CLOSED', 'TARGET_CHANGED', 'STALE_TARGET', 'EMPTY_FIELD', 'FOCUS_EXPIRED', 'ENTRY_OPTIONS', 'SEQUENCE_TOO_LONG', 'SEQUENCE_FOCUS', 'BACKUP_INVALID')
    return value if value in allowed else 'ACTION_FAILED'
