import json
import os
from vault_app.crypto import hex_decode


def valid_hex(value, length):
    return isinstance(value, str) and len(value) == length and all(c in '0123456789abcdef' for c in value)


class Pairing:
    def __init__(self, path='/vault-pairing.json'):
        self.path = path

    def read(self):
        try:
            with open(self.path, 'r') as handle:
                raw = handle.read(257)
            value = json.loads(raw)
            if len(raw) > 256 or set(value) != {'client', 'key'}:
                return None
            if not valid_hex(value['client'], 32) or not valid_hex(value['key'], 64):
                return None
            return value
        except Exception:
            return None

    def save(self, client, key):
        if not valid_hex(client, 32) or not valid_hex(key, 64):
            raise ValueError('PAIRING')
        value = {'client': client, 'key': key}
        temporary = self.path + '.tmp'
        with open(temporary, 'w') as handle:
            json.dump(value, handle)
            handle.flush()
        check = Pairing(temporary).read()
        if check != value:
            raise OSError('PAIRING_VERIFY')
        os.rename(temporary, self.path)
        if self.read() != value:
            raise OSError('PAIRING_VERIFY')

    def forget(self):
        for path in (self.path, self.path + '.tmp'):
            try:
                os.stat(path)
            except OSError as exc:
                if exc.args[0] == 2:
                    continue
                raise
            os.remove(path)
            try:
                os.stat(path)
            except OSError as exc:
                if exc.args[0] == 2:
                    continue
                raise
            raise OSError('PAIRING_DELETE')

    def key(self, client):
        value = self.read()
        if value is None or value['client'] != client:
            raise ValueError('NOT_PAIRED')
        return hex_decode(value['key'])
