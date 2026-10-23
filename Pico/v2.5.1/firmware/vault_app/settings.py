VERSION = "2.5.1"
AUTOLOCK = (30, 60, 120, 300, 600, 0)
MAX_ENTRIES = 24
MAX_FIELD = 512
MAX_PAYLOAD = 8192
KDF_ITERATIONS = 4000
MIN_PIN = 6
MAX_PIN = 10
DEFAULT_SETTINGS = {"auto_lock_seconds": 120, "keyboard_layout": "US"}


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULT_SETTINGS):
        raise ValueError("SETTINGS")
    if type(value["auto_lock_seconds"]) is not int or value["auto_lock_seconds"] not in AUTOLOCK:
        raise ValueError("SETTINGS")
    if value["keyboard_layout"] not in ("US", "DE"):
        raise ValueError("SETTINGS")
    return dict(value)
