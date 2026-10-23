

# Password Vault Prototype v1 - CircuitPython 10.x / RP2040
# Preserves the known-working LCD driver and GPIO assignments.
# Prototype only; see README_vault_v1.txt for limitations.
import board, busio, time, digitalio, rotaryio, sdcardio, storage, os
import json, hashlib, binascii, struct, traceback
try:
    import aesio
    CRYPTO_AVAILABLE = True
except Exception as exc:
    aesio = None
    CRYPTO_AVAILABLE = False
    print("AES unavailable:", repr(exc))
try:
    import usb_cdc
    USB_DATA = usb_cdc.data
except Exception:
    USB_DATA = None

# ---------- Known-working LCD driver ----------
i2c = busio.I2C(board.GP1, board.GP0)
LCD_ADDR = 0x27
LCD_RS = 0x01
LCD_EN = 0x04
LCD_BACKLIGHT = 0x08

def write_expander(data):
    while not i2c.try_lock():
        pass
    try:
        i2c.writeto(LCD_ADDR, bytes([data]))
    finally:
        i2c.unlock()

def pulse_enable(data):
    write_expander(data | LCD_EN)
    time.sleep(0.000001)
    write_expander(data & ~LCD_EN)
    time.sleep(0.00005)

def write4bits(data):
    data |= LCD_BACKLIGHT
    write_expander(data)
    pulse_enable(data)

def lcd_command(command):
    write4bits(command & 0xF0)
    write4bits((command << 4) & 0xF0)

def lcd_data(data):
    write4bits((data & 0xF0) | LCD_RS)
    write4bits(((data << 4) & 0xF0) | LCD_RS)

def lcd_init():
    time.sleep(0.05)
    write4bits(0x30); time.sleep(0.005)
    write4bits(0x30); time.sleep(0.005)
    write4bits(0x30); time.sleep(0.001)
    write4bits(0x20); time.sleep(0.001)
    lcd_command(0x28)
    lcd_command(0x08)
    lcd_command(0x01); time.sleep(0.002)
    lcd_command(0x06)
    lcd_command(0x0C)
    write_expander(LCD_BACKLIGHT)

def lcd_set_cursor(column, row):
    addresses = [0x00, 0x40, 0x14, 0x54]
    lcd_command(0x80 | (addresses[row] + column))

def lcd_print(text):
    for char in text:
        code = ord(char)
        lcd_data(code if 0 <= code <= 0xFF else ord('?'))

def lcd_clear_line(row):
    lcd_set_cursor(0, row)
    lcd_print(" " * 20)

def show_screen(lines):
    # Preserve the proven line-by-line LCD update behavior.
    for row in range(4):
        line = str(lines[row])[:20] if row < len(lines) else ""
        lcd_clear_line(row)
        lcd_set_cursor(0, row)
        lcd_print(line)

# ---------- Rotary encoder ----------
encoder = rotaryio.IncrementalEncoder(board.GP2, board.GP3)
button = digitalio.DigitalInOut(board.GP4)
button.direction = digitalio.Direction.INPUT
button.pull = digitalio.Pull.UP
last_position = encoder.position
button_prev = not button.value
button_down_at = 0.0
button_last_change = 0.0
button_long_sent = False
DEBOUNCE = 0.05
LONG_PRESS = 0.75

# ---------- SD card ----------
sd_ready = False
sd_error = ""
try:
    spi = busio.SPI(clock=board.GP10, MOSI=board.GP11, MISO=board.GP12)
    sd = sdcardio.SDCard(spi, board.GP13, baudrate=1000000)
    vfs = storage.VfsFat(sd)
    storage.mount(vfs, "/sd")
    sd_ready = True
    print("SD mounted; existing files:", os.listdir("/sd"))
except Exception as exc:
    sd_error = repr(exc)
    print("SD INITIALIZATION FAILED:", sd_error)
    traceback.print_exception(exc)

# ---------- USB HID keyboard (requires adafruit_hid in /lib) ----------
HID_READY = False
keyboard_layout = None
try:
    import usb_hid
    from adafruit_hid.keyboard import Keyboard
    from adafruit_hid.keyboard_layout_us import KeyboardLayoutUS
    from adafruit_hid.keycode import Keycode
    keyboard = Keyboard(usb_hid.devices)
    keyboard_layout = KeyboardLayoutUS(keyboard)
    HID_READY = True
except Exception as exc:
    print("USB HID unavailable; install adafruit_hid in /lib:", repr(exc))

# ---------- Paths and parameters ----------
META_PATH = "/sd/vault_meta.json"
DATA_PATH = "/sd/vault_data.json"
SETTINGS_PATH = "/sd/settings.json"
MAX_FAILURES = 5
KDF_ITERATIONS = 4000
VAULT_VERSION = 1
AUTOLOCK_OPTIONS = [0, 30, 60, 120, 300, 600]
TEXT_CHARS = list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ._-@!#$%&*+=?/:;()[]{}")
TEXT_ACTIONS = ["<DEL>", "<OK>"]
meta = None
settings = {"auto_lock_seconds": 120}
vault_entries = []
active_keys = None
vault_open = False
last_activity = time.monotonic()
usb_line_buffer = b""

# ---------- SHA-256, HMAC and PBKDF2 ----------
def sha256(data):
    return hashlib.new("sha256", data).digest()

def hmac_sha256(key, message):
    if len(key) > 64:
        key = sha256(key)
    if len(key) < 64:
        key += b"\x00" * (64 - len(key))
    inner = bytes([x ^ 0x36 for x in key])
    outer = bytes([x ^ 0x5C for x in key])
    return sha256(outer + sha256(inner + message))

def constant_time_equal(left, right):
    if len(left) != len(right):
        return False
    diff = 0
    for index in range(len(left)):
        diff |= left[index] ^ right[index]
    return diff == 0

def pbkdf2_sha256(password, salt, iterations, output_length):
    result = bytearray()
    block_number = 1
    while len(result) < output_length:
        u_value = hmac_sha256(password, salt + struct.pack(">I", block_number))
        accumulator = bytearray(u_value)
        for _ in range(iterations - 1):
            u_value = hmac_sha256(password, u_value)
            for index in range(len(accumulator)):
                accumulator[index] ^= u_value[index]
        result.extend(accumulator)
        block_number += 1
    return bytes(result[:output_length])

def random_bytes(length):
    # Fail closed. Never substitute time or random.random for cryptographic randomness.
    value = os.urandom(length)
    # Some CircuitPython documentation/types describe this binary result as str.
    # Convert byte-valued characters directly, without UTF-8 transformation.
    if isinstance(value, str):
        value = bytes([ord(char) for char in value])
    else:
        value = bytes(value)
    if len(value) != length:
        raise RuntimeError("os.urandom returned the wrong length")
    return value

def derive_keys(pin, salt, iterations):
    derived = pbkdf2_sha256(pin.encode("ascii"), salt, iterations, 64)
    return derived[:32], derived[32:]

def hex_encode(value):
    return binascii.hexlify(value).decode("ascii")

def hex_decode(value):
    return binascii.unhexlify(value.encode("ascii"))

def file_exists(path):
    try:
        handle = open(path, "r")
        handle.close()
        return True
    except OSError:
        return False

def read_json(path):
    with open(path, "r") as handle:
        return json.load(handle)

def write_json(path, value):
    # Small v1 files; writes are not crash-atomic. Keep backups of test data.
    with open(path, "w") as handle:
        json.dump(value, handle)
        handle.flush()

def save_meta():
    write_json(META_PATH, meta)

def load_settings():
    global settings
    settings = {"auto_lock_seconds": 120}
    try:
        candidate = read_json(SETTINGS_PATH)
        seconds = int(candidate.get("auto_lock_seconds", 120))
        if seconds in AUTOLOCK_OPTIONS:
            settings["auto_lock_seconds"] = seconds
    except Exception:
        pass

def save_settings():
    try:
        write_json(SETTINGS_PATH, settings)
        return True
    except Exception as exc:
        print("Could not save settings:", repr(exc))
        return False

def encrypted_vault_blob(entries, enc_key, mac_key):
    nonce = random_bytes(16)
    plaintext = json.dumps(entries).encode("utf-8")
    ciphertext = bytearray(len(plaintext))
    aesio.AES(enc_key, aesio.MODE_CTR, IV=nonce).encrypt_into(plaintext, ciphertext)
    ciphertext = bytes(ciphertext)
    tag = hmac_sha256(mac_key, b"pico-vault-v1" + nonce + ciphertext)
    return {"version": VAULT_VERSION, "nonce": hex_encode(nonce),
            "ciphertext": hex_encode(ciphertext), "tag": hex_encode(tag)}

def decrypt_vault_blob(blob, enc_key, mac_key):
    if int(blob.get("version", 0)) != VAULT_VERSION:
        raise ValueError("Unsupported vault file version")
    nonce = hex_decode(blob["nonce"])
    ciphertext = hex_decode(blob["ciphertext"])
    tag = hex_decode(blob["tag"])
    expected = hmac_sha256(mac_key, b"pico-vault-v1" + nonce + ciphertext)
    if not constant_time_equal(tag, expected):
        raise ValueError("Vault authentication failed; wrong key or changed file")
    plaintext = bytearray(len(ciphertext))
    aesio.AES(enc_key, aesio.MODE_CTR, IV=nonce).decrypt_into(ciphertext, plaintext)
    parsed = json.loads(bytes(plaintext).decode("utf-8"))
    if not isinstance(parsed, list):
        raise ValueError("Vault data format is invalid")
    for item in parsed:
        if not isinstance(item, dict) or not all(k in item for k in ("site", "username", "password")):
            raise ValueError("Vault entry format is invalid")
    return parsed

def write_encrypted_vault(entries, keys):
    if not CRYPTO_AVAILABLE:
        raise RuntimeError("aesio is unavailable")
    write_json(DATA_PATH, encrypted_vault_blob(entries, keys[0], keys[1]))

def load_encrypted_vault(keys):
    return decrypt_vault_blob(read_json(DATA_PATH), keys[0], keys[1])

# ---------- USB serial recovery utility protocol ----------
def send_usb_reply(message):
    if USB_DATA is not None:
        try:
            USB_DATA.write((message + "\r\n").encode("ascii"))
        except Exception as exc:
            print("USB serial reply error:", repr(exc))

def process_usb_command(line):
    global meta
    command = line.strip().upper()
    if command == "PING":
        send_usb_reply("PONG")
    elif command == "RESET_LOCKOUT":
        if meta is None or not sd_ready or not file_exists(META_PATH):
            send_usb_reply("ERR VAULT_NOT_INITIALIZED")
            return
        try:
            meta["failed_attempts"] = 0
            save_meta()
            send_usb_reply("OK LOCKOUT_CLEARED; PIN_STILL_REQUIRED")
            show_screen(["PC recovery tool", "Attempt counter reset", "Your PIN is still", "required to unlock"])
        except Exception as exc:
            send_usb_reply("ERR STORAGE_FAILURE")
            print("Recovery reset failed:", repr(exc))

def poll_usb_recovery():
    global usb_line_buffer
    if USB_DATA is None:
        return
    try:
        waiting = USB_DATA.in_waiting
        if waiting:
            usb_line_buffer += USB_DATA.read(min(waiting, 128))
            if len(usb_line_buffer) > 256:
                usb_line_buffer = b""
            while b"\n" in usb_line_buffer:
                raw, usb_line_buffer = usb_line_buffer.split(b"\n", 1)
                try:
                    process_usb_command(raw.decode("ascii"))
                except Exception:
                    send_usb_reply("ERR BAD_COMMAND")
    except Exception as exc:
        print("USB data poll:", repr(exc))

def read_button_event():
    global button_prev, button_down_at, button_last_change, button_long_sent
    now = time.monotonic()
    pressed = not button.value
    if pressed != button_prev and now - button_last_change >= DEBOUNCE:
        button_prev = pressed
        button_last_change = now
        if pressed:
            button_down_at = now
            button_long_sent = False
        elif not button_long_sent:
            return "click"
    if pressed and not button_long_sent and now - button_down_at >= LONG_PRESS:
        button_long_sent = True
        return "long"
    return None

def next_input(timeout_enabled=True):
    global last_position, last_activity, vault_open
    while True:
        poll_usb_recovery()
        now = time.monotonic()
        if timeout_enabled and vault_open:
            seconds = int(settings.get("auto_lock_seconds", 120))
            if seconds > 0 and now - last_activity >= seconds:
                vault_open = False
                return 0, "timeout"
        position = encoder.position
        movement = position - last_position
        if movement:
            last_position = position
            last_activity = now
            return movement, None
        event = read_button_event()
        if event is not None:
            last_activity = now
            return 0, event
        time.sleep(0.01)

def show_message(lines, wait=True, timeout_enabled=True):
    show_screen(lines)
    if wait:
        while True:
            movement, event = next_input(timeout_enabled=timeout_enabled)
            if event in ("click", "long", "timeout"):
                return event

def menu_select(title, items, default=0):
    if not items:
        return -1
    selected = default % len(items)
    while True:
        start = (selected // 3) * 3
        lines = [title[:20]]
        for row in range(3):
            index = start + row
            if index < len(items):
                lines.append(((">" if index == selected else " ") + str(items[index]))[:20])
            else:
                lines.append("")
        lines.append("Turn=move Hold=back")
        show_screen(lines)
        movement, event = next_input()
        if event == "timeout":
            return -2
        if event == "long":
            return -1
        if event == "click":
            return selected
        if movement:
            selected = (selected + movement) % len(items)

def enter_pin(prompt, allow_cancel=False):
    digits = ""
    candidate = 0
    while True:
        show_screen([prompt[:20], "PIN: " + ("*" * len(digits))[:13],
                     "Next digit: " + str(candidate), "Click=add Hold=done"])
        movement, event = next_input(timeout_enabled=vault_open)
        if event == "timeout":
            return None
        if movement:
            candidate = (candidate + movement) % 10
        elif event == "click":
            if len(digits) < 10:
                digits += str(candidate)
                candidate = 0
        elif event == "long":
            if digits:
                return digits
            if allow_cancel:
                return None

def create_vault(pin):
    global meta, vault_entries, active_keys
    if not CRYPTO_AVAILABLE:
        raise RuntimeError("aesio is missing; refusing plaintext storage")
    show_screen(["Creating encrypted", "vault...", "Please wait", ""])
    salt = random_bytes(16)
    enc_key, mac_key = derive_keys(pin, salt, KDF_ITERATIONS)
    verifier = hmac_sha256(mac_key, b"pico-vault-pin-check-v1")
    new_meta = {"version": VAULT_VERSION, "salt": hex_encode(salt),
                "iterations": KDF_ITERATIONS, "verifier": hex_encode(verifier),
                "failed_attempts": 0}
    write_encrypted_vault([], (enc_key, mac_key))
    write_json(META_PATH, new_meta)
    meta = new_meta
    vault_entries = []
    active_keys = (enc_key, mac_key)

def setup_flow():
    while True:
        show_message(["First-time setup", "Choose a 1-10 digit", "PIN. Click adds a", "digit; hold finishes"], timeout_enabled=False)
        first = enter_pin("Set new PIN", allow_cancel=False)
        if not first:
            continue
        show_message(["Confirm PIN", "Enter it again", "Click adds digit", "Hold finishes"], timeout_enabled=False)
        second = enter_pin("Confirm PIN", allow_cancel=False)
        if first != second:
            show_message(["PINs did not match", "Please start again", "Click to continue", ""], timeout_enabled=False)
            continue
        try:
            create_vault(first)
            show_message(["Vault created", "PIN verifier saved", "Click to unlock", ""], timeout_enabled=False)
            return True
        except Exception as exc:
            print("Vault setup failed:", repr(exc))
            traceback.print_exception(exc)
            show_message(["Setup failed", str(exc)[:20], "Check Shell / SD", "Click to retry"], timeout_enabled=False)
            return False

def ensure_unlocked():
    global active_keys, vault_entries, meta, vault_open, last_activity
    while True:
        poll_usb_recovery()
        try:
            meta = read_json(META_PATH)
            if "failed_attempts" not in meta:
                meta["failed_attempts"] = 0
        except Exception as exc:
            show_message(["Metadata error", "Do not format SD", "Check Shell output", "Click to retry"], timeout_enabled=False)
            print("Cannot read metadata:", repr(exc))
            continue
        if int(meta.get("failed_attempts", 0)) >= MAX_FAILURES:
            show_screen(["UNLOCK LOCKED", "Run PC recovery", "tool to reset tries", "PIN still required"])
            while int(meta.get("failed_attempts", 0)) >= MAX_FAILURES:
                poll_usb_recovery()
                time.sleep(0.05)
            continue
        pin = enter_pin("Unlock vault")
        if pin is None:
            continue
        try:
            show_screen(["Checking PIN...", "Please wait", "", ""])
            salt = hex_decode(meta["salt"])
            enc_key, mac_key = derive_keys(pin, salt, KDF_ITERATIONS)
            expected = hex_decode(meta["verifier"])
            actual = hmac_sha256(mac_key, b"pico-vault-pin-check-v1")
            if not constant_time_equal(expected, actual):
                meta["failed_attempts"] = int(meta.get("failed_attempts", 0)) + 1
                save_meta()
                remaining = max(0, MAX_FAILURES - meta["failed_attempts"])
                row3 = str(remaining) + " tries remain" if remaining else "Use PC recovery"
                show_message(["Incorrect PIN", row3, "", "Click to continue"], timeout_enabled=False)
                continue
            show_screen(["Unlocking vault...", "Checking encrypted", "data integrity", "Please wait"])
            decrypted_entries = load_encrypted_vault((enc_key, mac_key))
            meta["failed_attempts"] = 0
            save_meta()
            vault_entries = decrypted_entries
            active_keys = (enc_key, mac_key)
            vault_open = True
            last_activity = time.monotonic()
            return True
        except Exception as exc:
            # Don't leave a decrypted vault or keys retained after a failed unlock path.
            active_keys = None
            vault_entries = []
            vault_open = False
            print("Unlock/decrypt failed:", repr(exc))
            traceback.print_exception(exc)
            show_message(["Vault error", str(exc)[:20], "Data not changed", "Click to retry"], timeout_enabled=False)

def edit_text_field(label, max_length, allow_empty=False):
    value = ""
    options = TEXT_CHARS + TEXT_ACTIONS
    choice = 0
    while True:
        candidate = options[choice]
        shown = value[-16:] if len(value) > 16 else value
        show_screen([label[:20], ("Text: " + shown)[:20], ("Select: " + candidate)[:20], "Click=use Hold=done"])
        movement, event = next_input()
        if event == "timeout":
            return None
        if movement:
            choice = (choice + movement) % len(options)
        elif event == "long":
            if value or allow_empty:
                return value
        elif event == "click":
            if candidate == "<DEL>":
                value = value[:-1]
            elif candidate == "<OK>":
                if value or allow_empty:
                    return value
            elif len(value) < max_length:
                value += candidate

def save_current_entries():
    write_encrypted_vault(vault_entries, active_keys)

def add_entry():
    global vault_entries
    site = edit_text_field("Account/site name", 32, allow_empty=False)
    if site is None:
        return
    if not site.strip():
        show_message(["Account name needed", "No entry added", "Click to continue", ""])
        return
    username = edit_text_field("Username (optional)", 64, allow_empty=True)
    if username is None:
        return
    password = edit_text_field("Password", 64, allow_empty=False)
    if password is None:
        return
    if not password:
        show_message(["Password is required", "No entry added", "Click to continue", ""])
        return
    vault_entries.append({"site": site[:32], "username": username[:64], "password": password[:64]})
    try:
        save_current_entries()
        show_message(["Entry saved", site[:20], "Encrypted on SD", "Click to continue"])
    except Exception as exc:
        vault_entries.pop()
        print("Entry save failed:", repr(exc))
        traceback.print_exception(exc)
        show_message(["Save failed", "Check Shell / SD", "Vault may be", "unchanged"])

def confirm_choice(title, first="No", second="Yes"):
    selected = menu_select(title, [first, second], default=0)
    return selected == 1

def type_text_to_host(label, text, press_enter=True):
    """Type one credential field immediately, then press Enter."""
    if not HID_READY or keyboard_layout is None:
        show_message(["USB HID not ready", "Install adafruit_hid", "in CIRCUITPY/lib", "Click to return"])
        return False
    try:
        # The menu selection click is the only confirmation needed to start typing.
        # A short pause allows the encoder button to settle before sending keys.
        show_screen([("Typing " + label)[:20], "Sending to focused", "host application", "Please wait..."])
        time.sleep(0.15)
        keyboard_layout.write(text)
        if press_enter:
            keyboard.send(Keycode.ENTER)
        show_message([(label + " typed")[:20], "Enter sent" if press_enter else "", "Check target app", "Click to return"])
        return True
    except Exception as exc:
        print("HID typing failed:", repr(exc))
        show_message(["Typing failed", str(exc)[:20], "Check USB HID", "Click to return"])
        return False


def type_username_and_password(username, password):
    """Type username, Tab, password, then Enter without another start click."""
    if not HID_READY or keyboard_layout is None:
        show_message(["USB HID not ready", "Install adafruit_hid", "in CIRCUITPY/lib", "Click to return"])
        return False
    try:
        show_screen(["Typing user+pass", "Username, Tab,", "Password, Enter", "Please wait..."])
        time.sleep(0.15)
        keyboard_layout.write(username)
        keyboard.send(Keycode.TAB)
        time.sleep(0.05)
        keyboard_layout.write(password)
        keyboard.send(Keycode.ENTER)
        show_message(["Credentials typed", "Enter sent", "Check target app", "Click to return"])
        return True
    except Exception as exc:
        print("Combined HID typing failed:", repr(exc))
        show_message(["Typing failed", str(exc)[:20], "Check USB HID", "Click to return"])
        return False


def wait_for_second_click(timeout_seconds=2.0):
    """Wait for a deliberate second click; rotation or hold cancels deletion."""
    global last_position, last_activity, vault_open
    show_screen(["Click again to", "DELETE this entry", "Turn/hold cancels", "Within 2 seconds"])
    deadline = time.monotonic() + timeout_seconds
    starting_position = encoder.position
    while time.monotonic() < deadline:
        poll_usb_recovery()
        now = time.monotonic()
        if vault_open:
            auto_lock_seconds = int(settings.get("auto_lock_seconds", 120))
            if auto_lock_seconds > 0 and now - last_activity >= auto_lock_seconds:
                vault_open = False
                return False
        position = encoder.position
        if position != starting_position:
            last_position = position
            last_activity = now
            return False
        event = read_button_event()
        if event == "click":
            last_activity = now
            return True
        if event == "long":
            last_activity = now
            return False
        time.sleep(0.01)
    return False


def delete_entry(index):
    global vault_entries
    if index < 0 or index >= len(vault_entries):
        return False
    site = vault_entries[index]["site"]
    if not wait_for_second_click():
        if vault_open:
            show_message(["Delete cancelled", site[:20], "Entry kept", "Click to continue"])
        return False
    old = vault_entries.pop(index)
    try:
        save_current_entries()
        show_message(["Entry deleted", site[:20], "Encrypted SD saved", "Click to continue"])
        return True
    except Exception as exc:
        vault_entries.insert(index, old)
        print("Delete failed:", repr(exc))
        show_message(["Delete failed", "Entry restored", "Check Shell / SD", "Click to continue"])
        return False


def entry_detail(index):
    while vault_open and 0 <= index < len(vault_entries):
        entry = vault_entries[index]
        options = ["Type username", "Type password", "Type user+password", "Delete entry", "Back"]
        selected = menu_select(entry["site"], options)
        if selected == -2:
            return
        if selected == -1 or selected == 4:
            return
        if selected == 0:
            if entry["username"]:
                type_text_to_host("Username", entry["username"], press_enter=True)
            else:
                show_message(["No username saved", "", "Entry unchanged", "Click to return"])
        elif selected == 1:
            type_text_to_host("Password", entry["password"], press_enter=True)
        elif selected == 2:
            type_username_and_password(entry["username"], entry["password"])
        elif selected == 3:
            delete_entry(index)
            return


def accounts_menu():
    if not vault_entries:
        show_message(["No saved entries", "Use Add entry", "to create one", "Click to return"])
        return
    selected = 0
    while vault_open and vault_entries:
        names = [entry["site"] for entry in vault_entries] + ["Back"]
        selected = menu_select("Saved accounts", names, default=min(selected, len(names) - 1))
        if selected in (-2, -1) or selected == len(names) - 1:
            return
        entry_detail(selected)

def seconds_label(value):
    if value == 0:
        return "Off"
    if value < 60:
        return str(value) + " sec"
    return str(value // 60) + " min"

def settings_menu():
    while vault_open:
        current = int(settings.get("auto_lock_seconds", 120))
        selected = menu_select("Settings", ["Auto-lock: " + seconds_label(current), "Back"])
        if selected in (-2, -1) or selected == 1:
            return
        index = AUTOLOCK_OPTIONS.index(current) if current in AUTOLOCK_OPTIONS else 3
        settings["auto_lock_seconds"] = AUTOLOCK_OPTIONS[(index + 1) % len(AUTOLOCK_OPTIONS)]
        if save_settings():
            show_message(["Auto-lock set to", seconds_label(settings["auto_lock_seconds"]), "Saved on SD card", "Click to continue"])
        else:
            show_message(["Settings save failed", "Using until reboot", "Check SD card", "Click to continue"])

def lock_vault():
    global vault_open, active_keys, vault_entries
    vault_open = False
    active_keys = None
    vault_entries = []
    show_screen(["Vault locked", "Session ended", "", ""])
    time.sleep(0.5)

def main_menu():
    global vault_open
    load_settings()
    while vault_open:
        selected = menu_select("PASSWORD VAULT", ["Accounts", "Add entry", "Settings", "Lock vault"])
        if selected == -2:
            vault_open = False
            return
        if selected == -1:
            continue
        if selected == 0:
            accounts_menu()
        elif selected == 1:
            add_entry()
        elif selected == 2:
            settings_menu()
        elif selected == 3:
            vault_open = False
            return

# ---------- Start ----------
lcd_init()
load_settings()

if not sd_ready:
    show_screen(["SD card unavailable", "Check card / wiring", "See serial Shell", "Restart after fix"])
    while True:
        poll_usb_recovery()
        time.sleep(0.25)

if not CRYPTO_AVAILABLE:
    show_screen(["Crypto unavailable", "aesio missing", "No plaintext mode", "Update CircuitPython"])
    while True:
        poll_usb_recovery()
        time.sleep(0.25)

while True:
    poll_usb_recovery()
    if not file_exists(META_PATH):
        setup_flow()
    else:
        if ensure_unlocked():
            main_menu()
            lock_vault()
