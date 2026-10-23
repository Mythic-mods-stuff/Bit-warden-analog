# Pico vault v2.3 — update an entry from the companion

Copied from v2.2 using commands, preserving every earlier release. Only necessary files were edited. Use with `../../PC/v0.3/`. No deployment or physical SD writes have been performed.

## Upgrade

Close the companion app. Hold the encoder button while connecting USB, then release it to enter maintenance. From this directory:

```sh
./update.sh --dry-run
./update.sh
```

The executable updater copies and verifies only changed/new firmware. From an unmodified v2.2 installation it selects exactly `vault_app/app.py`, `vault_app/companion.py` and `vault_app/settings.py`. All other firmware and update.sh are copied byte-identically. It leaves credentials, PIN, preferences and pairing records alone. No CircuitPython reinstall, new PIN, new parts, or SD format is needed.

Eject CIRCUITPY and any visible SD volume, unplug, and reconnect normally. Launch the matching app:

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.3"
./run.sh
```

Existing v0.2 pairing records remain usable. If unpaired, Connect first, unlock on the Pico, open Settings → Companion PC → Pair computer, click Pair in the app, compare the codes and physically approve. Return the Pico to its main menu before adding entries.

The hello capabilities changed. Use v2.3 with companion v0.3; older app/firmware pairs remain in their original folders. The vault file format, boot profile, encryption, storage, HID, generator on the Pico, input driver, settings schema and factory-reset behavior are unchanged.

## Update an existing credential

1. Connect the app and unlock the Pico.
2. On the Pico browse Credentials, select the intended entry and choose Update from PC. This opens a 60-second window for that entry.
3. In the app choose Update selected entry. Check Change username and/or Change password; enter replacement values. The site is selected and retained on the Pico.
4. An unchecked field is preserved. A checked empty username explicitly clears it. A checked password must be nonempty. Neither existing field is sent to the app.
5. Click Send update for approval. Review the full account name across two LCD rows and the changed field names in the title.
6. Rotate from the default Reject to Approve and click. A button already held or its release cannot approve. A long press rejects.
7. Wait for Waiting for approval → Saving → Verified. Only Verified means the existing encrypted snapshot writer completed read-back verification. The app clears its password field then.

The update window is tied to a fresh opaque token, the selected entry index, the current vault generation and the session. A stale token or changed selection/generation fails. Opening a new window, reconnecting, locking or expiry cancels the old one. The original window deadline is retained during submission; requests do not extend it or auto-lock. No new entry is appended by an update, including when the vault already has 24 entries. Duplicate site/username combinations are rejected instead of overwritten.

Account names used in this confirmation must be printable ASCII, up to 32 characters, so the entire name is checkable on the LCD. Rename a non-ASCII account on the Pico first if needed. Username/password limits remain 64 characters; both the resulting entry and the keyboard layout are preflighted, including unchanged fields. USB HID typing remains a separate physical action.

## Generator and uncertain saves

The desktop generator obtains the unlocked Pico's layout using an authenticated request, then generates locally using Python secrets. Length and lowercase/uppercase/numbers/symbols/German groups are configurable. German characters are included only with DE; symbols include space. Every selected available group must occur, so the minimum length equals their count (US all-groups: 4, DE: 5). The default is 16 characters; maximum 64. Very short or limited-group choices are weaker. Generation fills the masked password field and never automatically submits it. A layout change after generation can still cause save preflight to reject unsupported characters.

Before submitting an add/update, the desktop persists a private marker containing only CHECK_PICO. Verified completion, confirmed rejection or confirmed cancellation clears it. A timeout, lost reply, app crash or disconnect leaves a Check the Pico warning, restored on reconnection even after restarting the app. Inspect the entry physically, then click I checked the Pico to acknowledge before another save. The app never automatically resubmits. If the desktop cannot store the marker, it does not submit credentials. A read-back failure locks the device and uses the existing explicit recovery policy.

Saving is announced after physical approval. The Pico waits until it has sent an authenticated saving response before starting the blocking storage operation. USB buffers do not prove the desktop displayed that response, so lost replies can still leave uncertain outcomes. Cancellation may be too late once the write starts. A completed save continues to report saved if a later cancellation arrives.

The marker is a workflow safeguard, not proof of exactly-once writes or a way to verify remotely what was saved. It contains no credentials. It is specific to the desktop's USB-serial record; losing/deleting the desktop configuration can remove the reminder. A Pico factory reset does not clear a marker on a disconnected PC. Inspect the freshly reset vault and acknowledge locally if needed.

## Security and tests

Validated: **120 firmware tests and 48 desktop tests passed**, including all 17 GTK tests on the available display. No hardware tests or deployment were performed.

The app has no vault-read, export, remote-unlock, lockout-reset or HID endpoint. Every add/update requires physical approval. The existing HMAC authentication and pairing key architecture are unchanged. USB transport remains unencrypted and requires a trusted direct connection; a compromised computer knows values entered/generated there. RP2040 extraction resistance, hardware entropy and secure memory erasure are not established. PIN-based offline guessing remains possible; this is an experimental vault.

See [acceptance and validation](docs/v2.3.md) and [protocol](../../PC/v0.3/PROTOCOL.md). Run host tests from the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.3/tests -v
cd PC/v0.3
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Hardware memory use, USB timing, encoder handling and LCD rendering still require Pico acceptance. Tests use dummy data and simulated hardware only.

## Rollback

Close the app, enter maintenance and run the preserved `../v2.2/update.sh`. Eject all drives and cold reconnect. Use the preserved `../../PC/v0.2/run.sh`. The boot profile and vault schema are unchanged; no data migration or format is necessary. Pairing remains compatible. An unresolved host marker is used only by v0.3; inspect the Pico before any manual retry when downgrading, since v0.2 does not enforce the new reminder.
