import json
import os
from pathlib import Path
import secrets
from vault_companion.pairing import PairStore


class Preferences:
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else PairStore().directory
        self.path = self.directory / 'preferences.json'

    def read(self):
        try:
            if self.path.is_symlink():
                return 5
            with self.path.open() as handle:
                raw = handle.read(129)
            value = json.loads(raw)
            if len(raw) > 128 or set(value) != {'typing_delay'} or type(value['typing_delay']) is not int or not 0 <= value['typing_delay'] <= 30:
                return 5
            return value['typing_delay']
        except (OSError, ValueError, TypeError):
            return 5

    def save(self, delay):
        if type(delay) is not int or not 0 <= delay <= 30:
            raise ValueError('Invalid delay')
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.directory.is_symlink() or self.directory.stat().st_uid != os.getuid():
            raise OSError('Unsafe preference directory')
        os.chmod(self.directory, 0o700)
        temporary = self.directory / ('.preferences-' + secrets.token_hex(16))
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, 'w') as handle:
                json.dump({'typing_delay': delay}, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
            descriptor = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
            if self.read() != delay:
                raise OSError('Preference verification failed')
        finally:
            temporary.unlink(missing_ok=True)
