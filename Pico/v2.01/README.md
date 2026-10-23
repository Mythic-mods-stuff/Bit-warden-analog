# Pico password vault v2.01

Full local source package, copied from `Pico/v2/` using `cp -a -- v2 v2.01`. The original v2 and v1.1 files are preserved. Only files needed for the new setting, clearer messages, tests, version identification, and release documentation were edited. This build has not been deployed by the agent.

## Changes

- While unlocked, Settings -> **SD in maint.: On/Off** toggles SD access in maintenance mode. Default is Off.
- Off: maintenance exposes only CIRCUITPY, as in v2.
- On: maintenance exposes CIRCUITPY and the SD card to the PC. The vault remains disabled; the SD filesystem is read-only to CircuitPython and writable by the PC.
- Normal mode still hides both drives, regardless of this preference.
- Shorter messages distinguish **No username saved**, **No password saved**, **Unsupported symbol**, failed setting saves, SD problems, and interrupted resets. No secret values or raw exception text are displayed.
- Existing v2 PINs, encrypted snapshots, auto-lock, HID output including Enter, and full-SD reset remain compatible. No vault migration is needed.

The non-secret preference lives at `/vault-maintenance.json` on Pico flash because maintenance must read it without unlocking the SD vault. It defaults Off if absent or malformed. Factory reset turns it Off. Pending factory reset blocks SD export until the reset is resolved.

Start with [the upgrade and hardware checks](docs/v2.01.md). `docs/current-build.md`, `docs/baseline.md`, and the rollback bundle are copied v2 historical references; this README and `docs/v2.01.md` describe the new release. See `docs/changes-from-v2.json` for per-file hashes identifying copied versus changed files.

The complete device package is in `firmware/`. For an existing v2 installation, only five changed device files and one new module need copying; `boot.py`, libraries, cryptography, and storage code are byte-identical to v2.

## Install with update.sh

Connect the Pico while holding the encoder button and confirm Maintenance mode.
Then run:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.01"
./update.sh
```

The script checks the mounted CIRCUITPY USB device, supported boot profile, and
matching Pico serial-console interface. It copies only changed/new firmware
files, verifies SHA-256 hashes, and leaves vault data, `settings.toml`, device
preferences, and unrelated files alone. It does not delete files, format a
card, unmount drives, or reboot the Pico. Eject CIRCUITPY and any visible SD
volume when it finishes, then reconnect without holding the encoder button.

Use `./update.sh --dry-run` for a preview. For a different CIRCUITPY mount path,
use `./update.sh --target /your/CIRCUITPY`. No sudo is needed. Host requirements:
Bash, Python 3, `findmnt`, and `udevadm` (available on the development PC).
If an update stops midway, stay in maintenance and retry before running the vault.

Run host tests from the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s Pico/v2.01/tests -v
```

Tests require the already-used host `cryptography` package and use temporary data and mocked hardware. USB enumeration and SD access still require Pico testing. Never copy host test files or docs onto the SD card as part of an upgrade.
