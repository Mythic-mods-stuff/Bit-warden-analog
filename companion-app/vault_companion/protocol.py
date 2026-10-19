import json
import re
import time

PROTOCOL_VERSION = 1
MAX_RESPONSE = 512


class ProtocolError(Exception):
    pass


class ResponseTimeout(Exception):
    pass


class Cancelled(Exception):
    pass


def encode_request(request_id, kind):
    if type(request_id) is not int or not 1 <= request_id <= 2147483647 or kind not in ('hello', 'status'):
        raise ProtocolError('Unsupported request')
    return (json.dumps({'protocol': PROTOCOL_VERSION, 'id': request_id, 'type': kind},
                       separators=(',', ':')) + '\n').encode('ascii')


def decode_response(raw, request_id, kind):
    if len(raw) > MAX_RESPONSE:
        raise ProtocolError('Device response is too large')
    try:
        value = json.loads(raw.decode('ascii'))
    except (ValueError, UnicodeError, RecursionError):
        raise ProtocolError('Unexpected device response') from None
    if not isinstance(value, dict):
        raise ProtocolError('Unexpected device response')
    if type(value.get('protocol')) is not int or value['protocol'] != PROTOCOL_VERSION:
        raise ProtocolError('Unsupported device protocol')
    if type(value.get('id')) is not int or not 1 <= value['id'] <= 2147483647:
        raise ProtocolError('Unexpected response ID')
    if value['id'] != request_id:
        return None
    if value.get('ok') is not True:
        raise ProtocolError('Device rejected the status request')
    common = {'protocol', 'id', 'ok'}
    if kind == 'hello':
        if set(value) != common | {'device', 'firmware', 'mode', 'capabilities'}:
            raise ProtocolError('Unexpected device information')
        if value['device'] != 'pico-vault' or value['mode'] != 'normal' or value['capabilities'] != ['status']:
            raise ProtocolError('Not a supported Pico vault')
        if not isinstance(value['firmware'], str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,32}', value['firmware']):
            raise ProtocolError('Invalid firmware version')
    elif kind == 'status':
        if set(value) != common | {'vault'} or value['vault'] not in ('locked', 'unlocked'):
            raise ProtocolError('Unexpected vault status')
    else:
        raise ProtocolError('Unsupported response')
    return value


class Session:
    def __init__(self, port, stop, timeout=2.5):
        self.port = port
        self.stop = stop
        self.timeout = timeout
        self.buffer = b''
        self.request_id = 0

    def request(self, kind):
        self.request_id = self.request_id % 2147483647 + 1
        request = encode_request(self.request_id, kind)
        if self.stop.is_set():
            raise Cancelled()
        if self.port.write(request) != len(request):
            raise OSError('USB write failed')
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.stop.is_set():
                raise Cancelled()
            chunk = self.port.read(128)
            if chunk:
                self.buffer += chunk
            while b'\n' in self.buffer:
                raw, self.buffer = self.buffer.split(b'\n', 1)
                response = decode_response(raw, self.request_id, kind)
                if response is not None:
                    return response
            if len(self.buffer) > MAX_RESPONSE:
                raise ProtocolError('Device response is too large')
        raise ResponseTimeout()
