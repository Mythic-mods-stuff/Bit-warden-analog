# Pico vault v2.2 — paired credential saving

Built by copying v2.1, then editing only the files needed for this release. Earlier releases are preserved. Nothing has been deployed or written to the physical SD card.

Use with `../companion-app-v0.2/`. The app can submit one new credential at a time. The unlocked Pico must approve each save. The app cannot unlock the vault, read stored credentials, trigger HID typing, reset lockouts, or export the vault.

## Upgrade

Close the companion app. Hold the encoder button while reconnecting USB to enter maintenance, then release it. From this directory:

```sh
./update.sh --dry-run
./update.sh
```

The executable updater copies and verifies only differing/new firmware files. It leaves credentials, the PIN, settings, maintenance preference, and pairing records alone. Four firmware files differ from v2.1: app.py, companion.py, settings.py and new pairing.py. Boot.py, code.py, libraries, crypto, storage, HID, generator and input are byte-identical. No CircuitPython reinstall, new PIN, or SD format is needed.

Eject CIRCUITPY and any visible SD volume, unplug, then reconnect normally. Firmware v2.2 and companion v0.2 use protocol 2; the previous companion v0.1 remains paired with firmware v2.1's protocol 1.

Launch:

```sh
cd "/home/user/Projects/Bit warden analog/companion-app-v0.2"
./run.sh
```

## Pair and save

1. Connect in the app first, then unlock on the Pico.
2. On the Pico choose Settings → Companion PC → Pair computer.
3. Click Pair this computer in the app. Compare its six-digit code with the Pico.
4. Only if both match, rotate the Pico selection from Reject to Approve and click. A button already held when the screen appears cannot approve it.
5. Click through the Pico's confirmation to return to the unlocked main menu.
6. Enter a dummy account, username and password in the app and Send to Pico for approval.
7. Check the entire account name on the Pico's two middle LCD rows, then select Approve and click. Reject is the default; a long press rejects.
8. Success appears only after the Pico has encrypted, saved, read back and verified the snapshot. The app then clears its password field.

One computer is remembered. Revoke it in unlocked Settings → Companion PC → Forget paired PC → Forget. To replace a computer, forget it on the Pico, then repeat pairing. If pairing succeeds on the Pico but saving the host record fails, forget and pair again.

Both pairing and save approvals expire after 60 seconds; a shorter auto-lock may end them sooner. USB removal locks the vault. Closing the serial connection cancels outstanding approval without changing normal standalone vault use. Remote traffic does not refresh auto-lock. No new parts are required.

Account names must use printable ASCII, 1–32 characters (not all spaces), so the full name can be checked on the LCD. Usernames may be empty and are limited to 64 characters; passwords require 1–64. Both must be supported by the Pico's selected US or German keyboard layout. A matching account name (case-insensitive) and exact username is rejected; existing entries are never overwritten remotely. Maximum 24 entries and existing encrypted payload limits still apply.

If a save is interrupted, fails, or its reply is lost, check the Pico before trying again. The app never automatically resubmits. A failed SD write locks the session and may require the existing explicit recovery flow. An uncertain outcome is not proof that nothing was saved.

## Security scope

Pairing uses a random 32-byte shared key, issued only after physical approval. Subsequent save requests and replies use HMAC-SHA256 with a fresh connection challenge, increasing counters, request IDs and direction-specific prefixes. This authenticates requests against unpaired software and detects altered authenticated replies. It does not provide encrypted USB transport: credential messages and the initial pairing key traverse the USB link in recoverable form. Pair only over a trusted direct USB connection. The comparison code is a physical workflow check, not an authenticated Diffie–Hellman exchange or a guarantee against an active USB intermediary.

The pairing key is not a vault decryption key. It is stored separately on Pico flash in `/vault-pairing.json`; it is readable in maintenance mode and is not hardware-protected. The desktop record is stored with mode 0600 inside its mode-0700 `~/.config/pico-vault-companion/` directory, indexed by a hash of the USB serial number. USB identity alone is not authenticated device identity. Protect pairing records and exclude them from source control and shared backups. A compromised paired PC can request saves, but each still needs physical approval. It already knows any new credential entered into the app.

Encryption and the PIN/KDF architecture remain unchanged, including their offline-guessing and physical-extraction limitations. Randomness uses the existing Pico `os.urandom` primitive; this release is not a hardware entropy audit. CircuitPython/GTK strings cannot be reliably zeroized. Factory reset still formats the entire SD as explicitly requested, and now also removes the Pico pairing record and temporary pairing file before declaring completion. It is not forensic flash erasure.

Protocol details and references: [desktop protocol](../companion-app-v0.2/PROTOCOL.md). Hardware acceptance: [release notes](docs/v2.2.md).

## Tests and rollback

Validated: **101 firmware tests and 28 desktop tests passed**, including all 10 GTK tests on the available display. No physical Pico testing or deployment has been performed.

Run from the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s v2.2/tests -v
cd companion-app-v0.2
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Tests use temporary files, mocked hardware, the actual firmware protocol, GTK widgets, and a pyserial pseudoterminal. They do not connect to the physical Pico or format a real SD card. On-device memory use, USB timing and LCD/encoder acceptance remain unverified.

To roll back to v2.1, enter maintenance and run preserved `../v2.1/update.sh`, then cold reconnect and use the old `../companion-app/run.sh`. Boot.py and the vault format are unchanged, so no manual boot replacement or data migration is necessary. The unused pairing.py and pairing record may remain; revoke the PC in v2.2 before rolling back if desired. Do not format the SD to roll back.
