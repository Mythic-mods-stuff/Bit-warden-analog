import json
import os
from pathlib import Path
import secrets
import stat


def valid_hex(value, length):
    return isinstance(value, str) and len(value) == length and all(c in '0123456789abcdef' for c in value)


class PairStore:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else Path.home() / '.config' / 'pico-vault-companion'

    def path(self, serial):
        import hashlib
        if not serial:
            raise ValueError('Device has no USB serial number')
        return self.directory / (hashlib.sha256(serial.encode()).hexdigest() + '.json')

    def load(self, serial):
        path = self.path(serial)
        try:
            if self.directory.is_symlink() or self.directory.stat().st_uid != os.getuid() or stat.S_IMODE(self.directory.stat().st_mode) & 0o077:
                return None
            if path.is_symlink() or path.stat().st_uid != os.getuid() or stat.S_IMODE(path.stat().st_mode) & 0o077:
                return None
            with path.open() as handle:
                raw = handle.read(257)
            value = json.loads(raw)
            if len(raw) > 256 or set(value) != {'client', 'key'}:
                return None
            if not valid_hex(value['client'], 32) or not valid_hex(value['key'], 64):
                return None
            return value
        except (OSError, ValueError, TypeError):
            return None

    def save(self, serial, value):
        if set(value) != {'client', 'key'} or not valid_hex(value['client'], 32) or not valid_hex(value['key'], 64):
            raise ValueError('Invalid pairing record')
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.is_symlink() or self.directory.stat().st_uid != os.getuid():
            raise OSError('Unsafe pairing directory')
        os.chmod(self.directory, 0o700)
        path = self.path(serial)
        temporary = self.directory / ('.pair-' + secrets.token_hex(16))
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'w') as handle:
                json.dump(value, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
            descriptor = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            if self.load(serial) != value:
                raise OSError('Pairing verification failed')
        finally:
            temporary.unlink(missing_ok=True)
