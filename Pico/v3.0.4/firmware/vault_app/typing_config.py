import json
import os


class TypingConfig:
    def __init__(self, path='/vault-typing.json'):
        self.path = path

    def read(self, path):
        with open(path, 'r') as handle:
            raw = handle.read(129)
        value = json.loads(raw)
        if len(raw) > 128 or not isinstance(value, dict) or set(value) != {'instant_typing'} or type(value['instant_typing']) is not bool:
            raise ValueError('TYPING_CONFIG')
        return value['instant_typing']

    def enabled(self):
        try:
            return self.read(self.path)
        except OSError as exc:
            return bool(exc.args and exc.args[0] == 2)
        except Exception:
            return False

    def save(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('TYPING_CONFIG')
        temporary = self.path + '.tmp'
        with open(temporary, 'w') as handle:
            json.dump({'instant_typing': enabled}, handle)
            handle.flush()
        if self.read(temporary) != enabled:
            raise OSError('TYPING_VERIFY')
        os.rename(temporary, self.path)
        if self.read(self.path) != enabled:
            raise OSError('TYPING_VERIFY')
