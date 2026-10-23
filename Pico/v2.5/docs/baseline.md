# Verified v1.1 baseline

## Evidence

The mounted Pico's `code.py`, `boot.py`, `boot_out.txt`, empty `settings.toml`, and all 26 files under `lib/` matched `Backups/Alpha v1.1/`. The owner confirmed this archive is the working firmware. Both `baseline/v1.1/` and the initial `firmware/` contain separate exact copies of these 30 files.

The Git base commit and capture timestamp are in `baseline-manifest.json`. Device checks were filesystem reads only. No serial connection, recovery command, firmware execution, or credential-file read was performed.

## File classification

| Existing path | Role |
| --- | --- |
| `Backups/Alpha v1.1/` | Verified current prototype; 770-line application plus boot configuration and libraries |
| `Backups/Alpha v1/` | Earlier complete vault; 702-line application |
| `stuff/code.py` | Earlier v1 application, effectively the same as Alpha v1 apart from leading whitespace |
| `stuff/README_vault_v1.txt` | Earlier instructions; HID confirmation descriptions do not match v1.1 |
| `stuff/vault_recovery.py` | PC utility that sends unauthenticated lockout reset over CDC |
| `code_old_ver/code_1.py` | Parallel 16x2 LCD experiment; not current wiring |
| `code_old_ver/code_2.py` | Direct PCF8574 LCD test |
| `code_old_ver/code_3.py` | LCD/encoder number-selection test |
| `code_old_ver/code_4.py` | SD number-saving hardware test |
| `code_old_ver/code_5.py` | Menu prototype with no implemented PIN authentication |

## Current behavior and limitations

The application combines LCD rendering, blocking menus, encoder input, vault operations, SD storage, authentication, cryptography, and USB handling in one file.

- SD paths: `/sd/vault_meta.json`, `/sd/vault_data.json`, `/sd/settings.json`.
- PIN: 1–10 digits; PBKDF2-HMAC-SHA256, 4,000 iterations, 64-byte derived material split into encryption/MAC keys.
- Encryption: AES-CTR with fresh 16-byte nonce and encrypt-then-HMAC-SHA256. Authentication is checked before decryption. All credential fields are encrypted together.
- Stored PIN verifier enables offline guesses. There is no protected per-device secret or independently generated vault data key.
- Metadata includes an iteration field, but unlock uses the firmware constant. Schema validation is limited.
- Five wrong PINs trigger UI lockout. CDC `RESET_LOCKOUT` clears the counter without authentication.
- `boot.py` enables console and data CDC; it does not disable USB mass storage. Development interfaces are outside the UI PIN boundary.
- HID uses US mapping. Selecting a field types immediately and sends Enter. Combined output sends username, Tab, password, Enter.
- Add, browse, delete, manual lock, and configurable auto-lock exist. Edit, factory reset, and layout selection do not.
- Password creation displays plaintext text. Arbitrary exception messages are logged/displayed and need sanitizing.
- Writes truncate live JSON files. Setup writes data and metadata separately. Missing/unreadable metadata can trigger setup over surviving vault data.
- Lock drops Python references without proving memory erasure. The entire decrypted credential list resides in memory when unlocked.
- Menu generation creates a fifth footer line that the four-line renderer discards. Encoder scaling and redraw effects need bench checks.

## Dependencies

Runtime reported by the installed boot report: CircuitPython 10.3.1, Raspberry Pi Pico / RP2040. Retain this runtime for baseline reproduction rather than updating it during unrelated work. A matching UF2 installer has not been archived in this workspace.

Built-in modules used by the application: `board`, `busio`, `time`, `digitalio`, `rotaryio`, `sdcardio`, `storage`, `os`, `json`, `hashlib`, `binascii`, `struct`, `traceback`, `aesio`, `usb_cdc`, and `usb_hid`.

The copied library inventory consists of `adafruit_hid`, `adafruit_bus_device`, `adafruit_character_lcd`, and `adafruit_mcp230xx`. Exact package versions have not been established from the compiled `.mpy` files; per-file hashes identify the verified bundle. The application directly imports HID keyboard, US layout, and keycodes. The direct PCF8574 driver does not use the character-LCD/MCP230xx packages, but the baseline retains them unchanged.

Python 3.14 and Git are available on the Arch host. CMake, Ninja, `arm-none-eabi-gcc`, and OpenOCD were not found in `PATH`; none is required for this milestone. The tracked virtual environment under `stuff/` is historical, not a portable dependency specification. Do not execute firmware under host Python: it initializes hardware and can write files at import/startup.

## Hardware reference

| Function | GPIO | Pico physical pin |
| --- | --- | --- |
| LCD SDA | GP0 | 1 |
| LCD SCL | GP1 | 2 |
| Encoder A / B / switch | GP2 / GP3 / GP4 | 4 / 5 / 6 |
| SD SCK / MOSI / MISO / CS | GP10 / GP11 / GP12 / GP13 | 14 / 15 / 16 / 17 |
| Encoder supply | 3V3(OUT) | 36 |
| LCD and current SD-adapter supply | VBUS | 40 |
| LCD ground / SD ground | GND | 38 / 18 |

LCD address: `0x27`. Constructor argument order is SCL, SDA: `busio.I2C(board.GP1, board.GP0)`. SD configured at 1 MHz. Encoder button uses an internal pull-up and active-low input.

Functionality is owner-verified; electrical margins have not been measured in this inspection. Check LCD-backpack pull-up voltage before further bench testing: a 5 V supply does not establish 3.3 V-safe SDA/SCL. Check the actual chip's input thresholds before changing pull-ups. Also verify SD-module logic levels and encoder counts per detent. Reference: [RP2040 datasheet](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf), [PCF8574 datasheet](https://www.ti.com/lit/ds/symlink/pcf8574.pdf).

## SD observations

The owner says any credentials are dummy data. The Linux mount reports `/run/media/user/4A21-0000` as exFAT and read-only. The firmware calls `storage.VfsFat`; compatibility with this card's actual format and the installed runtime has not been established. Do not infer that a write succeeds from the files' presence or change the filesystem without approval.

Filename-only inventory observed at capture: `1.txt`, `3.txt`, `38.txt`, `44.txt`, `52.txt`, `78.txt`, `9.txt`, `982.txt`, `PICO_TEST.TXT`, `settings.json`, `vault_data.json`, `vault_meta.json`. Contents were not read or copied. The numbered files and `PICO_TEST.TXT` are outside the vault-owned deletion set.

## Baseline validation

Inspection checks: all project Python sources parsed successfully using `ast.parse`; three dummy HMAC cases and three dummy PBKDF2 cases matched Python standard-library references. Only extracted pure cryptographic helper functions were executed for those checks. These checks do not certify the cryptographic construction, randomness, AES operation on-device, or security of the platform.

Hardware reproduction is pending owner testing. No deployment, SD-write test, failed-PIN test, HID test, reset, or power-cut test has been run in this milestone.
