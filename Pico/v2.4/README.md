# Pico vault v2.4 — companion selection, delete and delayed HID

Copied from v2.3 and extended for companion v0.4. Earlier releases are preserved. Target: the original RP2040 Pico, existing 20×4 LCD, encoder and SPI SD adapter. No new parts or libraries are required. No firmware has been deployed or physical SD data changed during development.

## Install

Close the old companion. Hold the encoder button while connecting USB, then release it to enter maintenance. Run:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.4"
./update.sh --dry-run
./update.sh
```

The executable updater copies/verifies changed/new firmware only, leaving SD credentials, PIN, device preferences and pairing records alone. From stock v2.3, four payload files differ: app.py, companion.py, settings.py and new management.py under vault_app/. Boot.py, code.py, libraries, encryption, storage, HID driver, local input and Pico-side random generator are copied unchanged.

Eject CIRCUITPY and any visible SD drive, unplug, then reconnect normally. Launch the matching app:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.4/run.sh"
```

Pairing records remain compatible; no new PIN, CircuitPython reinstall or SD format is needed. Hello capabilities changed, so use firmware v2.4 with app v0.4. Older release pairs remain available as fallbacks.

## New companion workflow

The paired app loads account/site names and usernames while the vault is unlocked. Passwords are never returned through the data API. Choose the entry directly in the app; opening Update from PC on the Pico is no longer necessary for this workflow. The legacy physical update window is retained for compatibility/testing.

- Edit selected opens the editor with the selected username and a blank password. Only explicitly checked fields change; a checked empty username clears it. A replacement password must be nonempty. The site remains unchanged.
- Delete selected requests deletion of that exact entry. Nothing changes until physical approval and a verified encrypted snapshot write. This removes the entry from the active vault; it does not securely erase flash or its older encrypted snapshot.
- Type selected requests username + Enter, password + Enter, or username → Tab → password → Enter. Select a delay from 0–30 seconds; default 5. It starts after approval on the Pico, not after the desktop click.

Every update, delete and typing action opens a Pico prompt defaulting to Reject. Rotate to Info and click to view the complete username over pages; non-ASCII characters use an ASCII escape representation. Repeated Info clicks cycle back to the account-name page. Rotate to OK and click to approve. A long press rejects. A button already held before the screen appears or its release cannot approve. Update titles name the changed fields; deletion has a prominent DELETE title. Typing Info includes the selected delay.

During the typing countdown move focus to the intended login field. The app does not bring itself forward for progress updates. Turn or click the encoder, press Cancel in the app, lock, or disconnect to stop. No HID report is sent before the countdown completes. During typing, cancellation can leave partial text and is reported as uncertain. Every mode automatically ends with Enter. At delay 0 output can start immediately after approval. If auto-lock expires before the countdown, it cancels output; configure auto-lock longer than the chosen delay when necessary.

Only Main/Credentials/entry-detail screens or a benign return-to-main notification accept new management requests. Active editors, pairing screens, reset flows and other pending actions are not interrupted. Account names used on the LCD approval screen must be printable ASCII and at most 32 characters; rename non-ASCII names on the Pico before using management actions. Metadata can still be listed. Usernames/passwords retain existing 64-character/layout restrictions.

## Selection and cancellation guarantees

Metadata is fetched one entry per authenticated request, bounded to 24 entries, with no password field. Each list has fresh opaque target handles tied to its generation and USB/unlock session. A save, lock, reconnect or new list invalidates old selections. A stale request fails instead of moving to another entry after deletion or sorting. The app automatically reloads after its own verified mutations; use Refresh entries after local Pico changes.

The app clears its visible list, search and private edit fields when it observes locked/disconnected/unknown status. Already disclosed metadata cannot be taken back from a compromised PC, and CircuitPython/GTK strings cannot be guaranteed zeroized. Metadata is not deliberately written to local files. The desktop stores pairing material, a credential-free outcome marker and the optional typing-delay preference only.

The existing uncertain-action marker now also covers deletion and typing. Before submitting, the app persists CHECK_PICO locally. A verified completed action or definite rejection/cancellation clears it. A lost reply/disconnect leaves a reminder across app restarts and blocks another action until you check the Pico and focused application, then acknowledge. Actions never automatically retry. If output already began, stopping cannot retract typed characters or undo Enter. These controls do not prove correct keyboard focus or successful website login.

## Security boundary

Listing names/usernames is newly authorized to the paired host while unlocked. There is no stored-password read/export endpoint, remote unlock or lockout reset. Password output is deliberately through USB HID after physical approval, so the receiving computer can see it. Pairing/HMAC authenticate requests and replies but USB transport remains unencrypted. Use a trusted direct connection. A compromised paired PC can retain disclosed metadata and values entered/generated there, and request actions; physical approval remains required for each write/delete/type.

Encryption, short-PIN/offline-guessing limitations, extractable RP2040 flash, maintenance access, recovery and full-card factory reset remain unchanged. No secure-boot, protected-key or forensic-erasure guarantees are added. Deletion can leave a recoverable previous encrypted generation until overwritten. Real hardware memory, USB timing and keyboard layout must still be tested.

## Test and rollback

137 firmware host tests and 72 desktop tests passed, including all 25 GTK tests. The launchers/updaters passed shell/help checks. Hardware acceptance is pending; no automatic deployment occurred.

Host tests use dummy files, simulated keyboard reports, the actual firmware protocol, GTK widgets and temporary serial pseudoterminals; they never open the physical Pico or format an SD card. See [acceptance](docs/v2.4.md) and [protocol](../../PC/v0.4/PROTOCOL.md).

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.4/tests -v
cd PC/v0.4
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

To roll back, close the app, enter maintenance and run preserved Pico/v2.3/update.sh, eject and cold reconnect, then launch PC/v0.3.1/run.sh. The vault format and boot profile are unchanged; no migration or format is needed. New management.py may remain unused. Check uncertain actions first; older apps have no browser/delete/type workflow.
