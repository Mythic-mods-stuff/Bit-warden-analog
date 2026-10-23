# Pico Vault Companion v0.2

Native GTK 4 app for Arch Linux, copied from v0.1 and extended with paired, physically approved credential saving. The old app remains in `../v0.1/`. Use this release with firmware `../../Pico/v2.2/`; previous protocol 1 firmware requires the old app.

## Install and launch

Enter Pico maintenance mode by holding the encoder button during USB connection, release it, then run:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.2"
./update.sh --dry-run
./update.sh
```

The updater is executable, verifies changed/new firmware only, and leaves SD data and device preferences alone. This app folder's `./update.sh` forwards to that same firmware updater; it never deploys unless run explicitly. Eject all Pico volumes and cold reconnect normally.

Start the desktop app:

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.2"
./run.sh
```

The launcher creates a local virtual environment and installs pinned pyserial if missing. GTK comes from Arch packages `gtk4 python-gobject`, already installed on this PC. No root privileges are needed. Preview with `./run.sh --demo`; the demo opens no serial port and disables pairing/saving. On another Arch setup, check serial access through the `uucp` group if needed; do not make serial devices world-writable. Close serial-console programs before connecting.

## First use

1. Click Connect, then unlock the Pico physically.
2. On the Pico: Settings → Companion PC → Pair computer. Then click Pair this computer here.
3. Compare both six-digit codes. If they match, rotate to Approve on the Pico and click. Reject is the default. Requests expire after 60 seconds or earlier auto-lock.
4. Click through the confirmation and return the Pico to its main menu.
5. Enter account/site, optional username and a password. Password is masked; Show password reveals it locally.
6. Send to Pico for approval. Check the full account name on its LCD, then select Approve and click. A long press rejects.
7. Wait for verified-save success. The app clears the password field after success and on disconnection.

The app remembers one pairing per USB serial number in private files under `~/.config/pico-vault-companion/`; Pico settings let you forget its one paired computer. If the Pico pairing record was removed or the host record lost, forget any old pairing on the Pico and pair again. A failed host pairing save may require the same recovery.

Only one new entry can be submitted at a time. Site: printable ASCII, 1–32 characters and not all spaces. Username: optional, max 64. Password: required, max 64. Username/password must match the Pico's selected US/DE keyboard layout. Existing account name plus exact username is rejected instead of overwritten. Browse/edit/delete and HID output remain on the physical device.

Cancel request sends cancellation; an already approved save can still have completed. A timeout, disconnect or uncertain save never triggers automatic resubmission. Check the entry on the Pico before manually sending again. A failed SD save locks the vault and may require explicit recovery.

## Limits

The app cannot read stored credentials, unlock the vault, remotely type, reset lockouts or export passwords. Every save requires physical approval. Standalone Pico operation remains available.

Pairing authenticates save requests/replies with HMAC-SHA256, a fresh session challenge and increasing counters. USB transport is not encrypted: use a trusted direct USB connection for pairing and credential entry. The code comparison does not protect against an active USB intermediary. Pairing keys are readable in maintenance mode and by the desktop user; they are not vault decryption keys or hardware-protected secrets. A compromised PC can read anything entered into this app. Strings cannot be reliably zeroized. See [protocol and threat boundaries](PROTOCOL.md).

## Verification

Validated: **101 firmware tests and 28 desktop tests passed**, including all 10 GTK tests on the available display. No physical Pico testing or deployment has been performed.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

The tests use actual firmware v2.2 through a simulated port, verified encrypted dummy saves, a real pyserial pseudoterminal, and GTK widget/main-loop tests. GTK tests skip without a usable display. The test-only host AES adapter needs `cryptography`; the desktop runtime does not. The physical Pico has not been connected by tests or updated automatically. See [firmware notes](../../Pico/v2.2/docs/v2.2.md) for hardware acceptance and rollback.
