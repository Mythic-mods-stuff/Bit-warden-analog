import json
import os


class BrowserConfig:
    def __init__(self, path='/vault-browser.json'):
        self.path = path

    def enabled(self):
        try:
            with open(self.path, 'r') as handle:
                raw = handle.read(129)
            value = json.loads(raw)
            return len(raw) <= 128 and set(value) == {'firefox_focus'} and value['firefox_focus'] is True
        except Exception:
            return False

    def save(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('BROWSER_CONFIG')
        temporary = self.path + '.tmp'
        with open(temporary, 'w') as handle:
            json.dump({'firefox_focus': enabled}, handle)
            handle.flush()
        if BrowserConfig(temporary).enabled() != enabled:
            raise OSError('BROWSER_VERIFY')
        with open(temporary, 'r') as handle:
            if json.load(handle) != {'firefox_focus': enabled}:
                raise OSError('BROWSER_VERIFY')
        os.rename(temporary, self.path)
        with open(self.path, 'r') as handle:
            if json.load(handle) != {'firefox_focus': enabled}:
                raise OSError('BROWSER_VERIFY')
