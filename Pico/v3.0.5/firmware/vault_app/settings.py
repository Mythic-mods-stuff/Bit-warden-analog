VERSION = "2.10"
AUTOLOCK = (30, 60, 120, 300, 600, 0)
MAX_ENTRIES = 24
MAX_FIELD = 512
MAX_PAYLOAD = 8192
KDF_ITERATIONS = 4000
MIN_PIN = 6
MAX_PIN = 128
DEFAULT_SETTINGS = {"auto_lock_seconds": 120, "keyboard_layout": "US"}


def validate(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULT_SETTINGS):
        raise ValueError("SETTINGS")
    auto_lock = value.get("auto_lock_seconds")
    if type(auto_lock) is not int or not (auto_lock in AUTOLOCK or 15 <= auto_lock <= 86400):
        raise ValueError("SETTINGS")
    if value["keyboard_layout"] not in ("US", "DE"):
        raise ValueError("SETTINGS")
    return dict(value)
