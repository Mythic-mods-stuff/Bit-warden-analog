# Pico vault v2.1 — companion status interface

Copied from v2.02 with `cp -a -- v2.02 v2.1`, preserving previous versions and all unchanged files byte for byte. The executable `update.sh` is copied unchanged and installs only differing firmware files. Nothing has been deployed by the agent.

This release supports the new `../../PC/v0.1/` desktop v0.1. Only device information and locked/unlocked status are available. It introduces no credential API, remote unlock, remote typing, lockout reset, or vault-data migration.

## Changed device files

- `firmware/boot.py`: normal mode enables CDC data without console; maintenance enables console without data.
- `firmware/vault_app/app.py`: poll the isolated status protocol after normal input/auto-lock handling.
- `firmware/vault_app/settings.py`: version 2.1.
- `firmware/vault_app/companion.py`: new bounded, read-only status protocol.

Code.py, encryption, storage, HID, random generation, maintenance SD preference, reset behavior and libraries remain unchanged. New/changed code has no comments. Details and hardware acceptance are in `docs/v2.1.md`; per-file hashes are in `docs/changes-from-v2.02.json`.

## Install and launch

In maintenance mode:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.1"
./update.sh
```

Eject both visible drives, unplug, then reconnect without holding the encoder button. A cold reconnect is required for the USB descriptor change. The vault remains usable independently, with HID as before; normal mode now also has the companion serial data port.

Launch the desktop app:

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.1"
./run.sh
```

Select the detected Pico and Connect. Lock/unlock on the physical device. Optional UI preview without any serial connection: `./run.sh --demo`.

## Verification

85 firmware host tests passed. The desktop has 16 passing tests, including actual pyserial over a temporary pseudoterminal and GTK widget checks. Real Pico USB enumeration, memory use and status during KDF work remain unverified. No hardware data was accessed or changed.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.1/tests -v
```

## Rollback

Because `boot.py` changed, the old v2.02 updater initially rejects the unfamiliar boot profile. To roll back, enter maintenance, first copy `Pico/v2.02/firmware/boot.py` over CIRCUITPY/boot.py, then run the preserved `Pico/v2.02/update.sh`. Eject drives and cold-reconnect. The extra companion.py can remain unused; data and PIN are still compatible. Do not format the SD card.
