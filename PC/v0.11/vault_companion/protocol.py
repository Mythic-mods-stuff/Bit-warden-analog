import hashlib
import hmac
import json
import re
import struct
import time
from vault_companion.pairing import valid_hex
from vault_companion.entry_options import validate_options

PROTOCOL_VERSION = 2
CAPABILITIES = ['status', 'pair', 'save', 'update', 'layout', 'save-progress', 'catalog', 'manage', 'hid-delay', 'long-fields', 'firefox-focus']
MAX_RESPONSE = 8192
ERRORS = {
    'BACKUP_INVALID': 'The backup has an invalid format or size. No restore was confirmed.',
    'ENTRY_OPTIONS': 'Check the folder, favourite flag and sequence steps.',
    'SEQUENCE_TOO_LONG': 'The sequence exceeds 4096 keyboard reports. Use fewer or shorter steps.',
    'SEQUENCE_FOCUS': 'Custom sequences use standalone HID. Disable Firefox focus on the Pico before requesting one.',
    'LOCKED': 'Unlock the Pico first.', 'BUSY': 'Return the Pico to its main menu.',
    'PAIRING_CLOSED': 'Pairing window is closed or expired. On the unlocked Pico open Settings → Companion PC → Pair computer, then click Pair here again.',
    'ALREADY_PAIRED': 'The Pico already remembers a computer. Choose Settings → Companion PC → Forget paired PC on the Pico, confirm, then open Pair computer and pair again. Vault entries and PIN are preserved.',
    'NOT_PAIRED': 'This computer is not paired with the Pico. If this is a new PC or its pairing record is missing, forget the previous PC on the Pico and pair again.',
    'AUTH_FAILED': 'Authentication failed. Reconnect or pair again.',
    'DUPLICATE': 'This account and username already exist. Check the entry on your Pico.',
    'VAULT_FULL': 'Vault capacity reached: 24 entries or the encrypted-data size limit. Shorten fields or remove an entry.',
    'LOW_MEMORY': 'The Pico ran out of memory. Lock and reboot before retrying.',
    'IO_FAILED': 'The Pico reported an I/O failure. Check USB and its storage; do not assume the action completed.',
    'ACTION_FAILED': 'The Pico could not complete the action. Check its screen before retrying.',
    'UNSUPPORTED_CHARACTER': 'A character cannot be displayed or typed with the selected Pico layout.',
    'UPDATE_CLOSED': 'On the Pico select an entry → Update from PC, then send the update.',
    'TARGET_CHANGED': 'The selected entry changed. Refresh the credential list and select it again.',
    'BAD_REQUEST': 'Check the fields and select at least one valid change.',
    'STALE_TARGET': 'The credential list changed. Refresh it and select the entry again.',
    'EMPTY_FIELD': 'That entry has no value for the selected typing action.',
    'FOCUS_EXPIRED': 'Firefox field confirmation expired. Select the page and retry deliberately.',
    'NOT_FOUND': 'Request expired or was cancelled. Check the Pico before trying again.',
}


class ProtocolError(Exception):
    pass


class RequestRejected(ProtocolError):
    pass


class ResponseTimeout(Exception):
    pass


class Cancelled(Exception):
    pass


def mac_message(direction, challenge, counter, request_id, body):
    return b'pico-vault-' + direction + b'-v2\x00' + bytes.fromhex(challenge) + struct.pack('>II', counter, request_id) + body.encode('ascii')


def encode_request(request_id, kind, **fields):
    if type(request_id) is not int or not 1 <= request_id <= 2147483647 or kind not in ('hello', 'status', 'pair_begin', 'pair_poll', 'pair_cancel', 'auth'):
        raise ProtocolError('Unsupported request')
    value = {'protocol': PROTOCOL_VERSION, 'id': request_id, 'type': kind}
    value.update(fields)
    raw = (json.dumps(value, separators=(',', ':')) + '\n').encode('ascii')
    if len(raw) > 12289:
        raise ProtocolError('Request is too large')
    return raw


def decode_response(raw, request_id, kind):
    if len(raw) > MAX_RESPONSE:
        raise ProtocolError('Device response is too large')
    try:
        value = json.loads(raw.decode('ascii'))
    except (ValueError, UnicodeError, RecursionError):
        raise ProtocolError('Unexpected device response') from None
    if not isinstance(value, dict) or type(value.get('protocol')) is not int or value['protocol'] != PROTOCOL_VERSION:
        raise ProtocolError('Use compatible firmware v2.5 or later with companion v0.9.')
    if type(value.get('id')) is not int or not 1 <= value['id'] <= 2147483647:
        raise ProtocolError('Unexpected response ID')
    if value['id'] != request_id:
        return None
    common = {'protocol', 'id', 'ok'}
    if value.get('ok') is not True:
        if value.get('ok') is not False or set(value) != common | {'error'} or not isinstance(value['error'], str):
            raise ProtocolError('Unexpected device response')
        raise ProtocolError(ERRORS.get(value['error'], 'Device rejected the request. Check the Pico.'))
    if kind == 'hello':
        if set(value) != common | {'device', 'firmware', 'mode', 'capabilities', 'challenge'}:
            raise ProtocolError('Unexpected device information')
        if value['device'] != 'pico-vault' or value['mode'] != 'normal' or value['capabilities'] not in (CAPABILITIES, CAPABILITIES + ['entry-options', 'remote-lock'], CAPABILITIES + ['entry-options', 'remote-lock', 'backup-restore', 'typing-profiles', 'sequence-waits']) or not valid_hex(value['challenge'], 64):
            raise ProtocolError('Use compatible firmware v2.5 or later with companion v0.9.')
        if not isinstance(value['firmware'], str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,32}', value['firmware']):
            raise ProtocolError('Invalid firmware version')
    elif kind == 'status':
        if set(value) != common | {'vault'} or value['vault'] not in ('locked', 'unlocked'):
            raise ProtocolError('Unexpected vault status')
    elif kind == 'auth':
        if set(value) != common | {'body', 'mac'} or not isinstance(value['body'], str) or not valid_hex(value['mac'], 64):
            raise ProtocolError('Unexpected authenticated response')
    else:
        allowed = common | {'state'}
        if kind == 'pair_begin':
            allowed.add('code')
            if not isinstance(value.get('code'), str) or not re.fullmatch(r'[0-9]{6}', value['code']):
                raise ProtocolError('Invalid pairing code')
        elif value.get('state') == 'paired':
            allowed.add('key')
            if not valid_hex(value.get('key'), 64):
                raise ProtocolError('Invalid pairing result')
        if set(value) != allowed or value.get('state') not in ('pending', 'paired', 'rejected', 'cancelled', 'failed'):
            raise ProtocolError('Unexpected pairing response')
    return value


class Session:
    def __init__(self, port, stop, timeout=4):
        self.port = port
        self.stop = stop
        self.timeout = timeout
        self.buffer = b''
        self.request_id = 0
        self.counter = 0
        self.challenge = None
        self.pair = None
        self.capabilities = []
        self.pending_status = None

    def request(self, kind, **fields):
        if self.stop.is_set():
            raise Cancelled()
        if self.pending_status is not None:
            if kind != 'status' or fields:
                raise ProtocolError('Waiting for the outstanding status reply')
            request_id = self.pending_status
        else:
            self.request_id = self.request_id % 2147483647 + 1
            request_id = self.request_id
            request = encode_request(request_id, kind, **fields)
            if self.port.write(request) != len(request):
                raise OSError('USB write failed')
            if kind == 'status':
                self.pending_status = request_id
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.stop.is_set():
                raise Cancelled()
            self.buffer += self.port.read(128)
            while b'\n' in self.buffer:
                raw, self.buffer = self.buffer.split(b'\n', 1)
                response = decode_response(raw, request_id, kind)
                if response is not None:
                    if kind == 'status':
                        self.pending_status = None
                    if kind == 'hello':
                        self.challenge = response['challenge']
                        self.capabilities = response['capabilities']
                    return response
            if len(self.buffer) > MAX_RESPONSE:
                raise ProtocolError('Device response is too large')
        raise ResponseTimeout()

    def authenticated(self, operation):
        if self.pair is None or self.challenge is None:
            raise ProtocolError('Pair this computer first.')
        self.counter += 1
        body = json.dumps(operation, separators=(',', ':'), ensure_ascii=True)
        key = bytes.fromhex(self.pair['key'])
        request_id = self.request_id % 2147483647 + 1
        tag = hmac.new(key, mac_message(b'request', self.challenge, self.counter, request_id, body), hashlib.sha256).hexdigest()
        response = self.request('auth', client=self.pair['client'], counter=self.counter, body=body, mac=tag)
        expected = hmac.new(key, mac_message(b'response', self.challenge, self.counter, request_id, response['body']), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, response['mac']):
            raise ProtocolError('Response authentication failed. Check the Pico before retrying.')
        try:
            value = json.loads(response['body'])
            if isinstance(value, dict) and value.get('ok') is False and set(value) == {'ok', 'error'}:
                raise RequestRejected(ERRORS.get(value['error'], 'Device rejected the request.'))
            if not isinstance(value, dict) or value.get('ok') is not True:
                raise ValueError()
            kind = operation.get('op')
            if kind.startswith(('backup_', 'restore_')) or kind == 'transfer_cancel':
                allowed = {'ok', 'state'}
                if value.get('state') == 'ready':
                    allowed.add('size')
                if value.get('state') == 'chunk':
                    allowed.update(('offset', 'data', 'size'))
                    if type(value.get('offset')) is not int or value['offset'] != operation.get('offset') or not isinstance(value.get('data'), str) or not 1 <= len(value['data']) <= 384 or any(ord(c) > 127 for c in value['data']):
                        raise ValueError()
                if 'size' in allowed and (type(value.get('size')) is not int or not 1 <= value['size'] <= 24576):
                    raise ValueError()
                if set(value) != allowed or value['state'] not in ('pending', 'pin', 'receiving', 'ready', 'chunk', 'saved', 'cancelled', 'rejected', 'uncertain'):
                    raise ValueError()
            elif kind == 'lock':
                if set(value) != {'ok', 'state'} or value['state'] != 'locked':
                    raise ValueError()
            elif kind in ('layout', 'update_prepare'):
                fields = {'ok', 'state', 'layout'} | ({'ticket'} if kind == 'update_prepare' else set())
                if set(value) != fields or value['state'] != 'ready' or value['layout'] not in ('US', 'DE'):
                    raise ValueError()
                if kind == 'update_prepare' and not valid_hex(value['ticket'], 32):
                    raise ValueError()
            elif kind == 'catalog_start':
                if set(value) != {'ok', 'state', 'catalog', 'count'} or value['state'] != 'catalog' or not valid_hex(value['catalog'], 32) or type(value['count']) is not int or not 0 <= value['count'] <= 24:
                    raise ValueError()
            elif kind == 'catalog_get':
                fields = {'ok', 'state', 'catalog', 'index', 'target', 'site', 'username'}
                if 'entry-options' in self.capabilities:
                    fields.update(('folder', 'favourite', 'sequence'))
                    if 'typing-profiles' in self.capabilities:
                        fields.update(('typing_delay', 'typing_layout'))
                        if value.get('typing_delay') is None:
                            candidate = dict(value)
                            candidate.pop('typing_delay', None)
                            validate_options(candidate)
                        else:
                            validate_options(value)
                    else:
                        validate_options(value)
                if set(value) != fields or value['state'] != 'entry' or value['catalog'] != operation['catalog'] or type(value['index']) is not int or value['index'] != operation['index'] or not valid_hex(value['target'], 32):
                    raise ValueError()
                for field, limit in (('site', 32), ('username', 512)):
                    encoded = value[field]
                    if not isinstance(encoded, str) or len(encoded) > limit * 8 or len(encoded) % 2 or any(c not in '0123456789abcdef' for c in encoded):
                        raise ValueError()
                    decoded = bytes.fromhex(encoded).decode('utf-8')
                    if len(decoded) > limit or any(ord(c) < 32 or ord(c) == 127 for c in decoded) or (field == 'site' and not decoded.strip()):
                        raise ValueError()
                    value[field] = decoded
            elif kind == 'entry_poll' and value.get('state') == 'focus':
                if set(value) != {'ok', 'state', 'phase', 'ticket', 'username_length', 'password_length'} or value['phase'] not in ('username', 'password') or not valid_hex(value['ticket'], 32) or any(type(value[field]) is not int or not 1 <= value[field] <= 512 for field in ('username_length', 'password_length')):
                    raise ValueError()
            elif kind == 'entry_poll' and value.get('state') == 'countdown':
                if set(value) != {'ok', 'state', 'remaining'} or type(value['remaining']) is not int or not 0 <= value['remaining'] <= 30:
                    raise ValueError()
            elif set(value) != {'ok', 'state'} or value['state'] not in ('pending', 'saving', 'saved', 'rejected', 'cancelled', 'uncertain', 'countdown', 'typing', 'typed', 'focus'):
                raise ValueError()
            return value
        except (ValueError, TypeError):
            raise ProtocolError('Unexpected save response') from None
