# Pico Vault Companion v0.11

Copied from v0.10. Adds an explicit GTK 4/PyGObject preflight check so incomplete `gi` namespace installations fail with actionable setup instructions. Use firmware v2.9 for encrypted backup/restore, Wait/Shift+Tab steps and per-entry layout/delay. Includes same-device automatic reconnection and a guided firmware updater. This companion update is prepared locally and has not been published; starting the app does not flash hardware.

## Run and edit

Close older instances, then run ./check-setup.sh and ./run.sh. The launcher creates its own .venv; GTK4/PyGObject come from the OS. See [setup](docs/setup.md) for permissions, pairing and maintenance instructions. Never run as root.

If the launcher reports that Python found a `gi` namespace but PyGObject is missing, install `gtk4` and `python-gobject` with pacman. Do not install `gi` or PyGObject with pip. If you installed the OS package while this companion was open, close it and start it again.

In an entry's editor enable Change folder, favourite or sequence. Build steps using the picker or enter tokens such as `username, enter, wait:2, password, enter`; `shift_tab` moves backwards. Set the Wait seconds control before adding a Wait step. There may be 1–12 steps, at least one username/password step and at most 60 seconds of waits; each wait is 1–30 whole seconds. Custom output still requires Firefox focus Off. No Enter is added implicitly.

The entry layout defaults to the Pico's global layout. Check Override starting delay for this entry to set 0–30 seconds; uncheck to inherit the companion focus delay. Profile settings also apply to standalone output, whose inherited delay is zero. Metadata saves still need physical approval and are encrypted on the SD card. Long output can be stopped by auto-lock or physical input.

## Backup and restore

Settings → Back up encrypted vault opens a local save dialog, then requires approval on the unlocked Pico. Only an encrypted, authenticated version-2 snapshot is downloaded. The app never gets its plaintext passwords or PIN. Store backups outside the source checkout and retain their original PIN; short PINs remain vulnerable to offline guesses.

Settings → Restore encrypted backup works on a paired Pico, including while locked or with a replacement empty card. It replaces all entries/vault settings: approve on the Pico and enter the backup PIN there. The Pico authenticates/decrypts before staging verified replacement writes and finishes locked. Wrong PINs are throttled. Pairing and hardware preferences stay unchanged. On a new/unpaired Pico, create an empty vault and pair first, then restore. Original version-1 files require the existing legacy import instead.

Old backups keep their old PIN after a live PIN change. Change PIN itself is only in Pico Settings and verifies current/new/confirmation values locally. See [recovery and rollback](../v2.9/README.md). If an outcome is uncertain, inspect the Pico before acknowledging or repeating; no action is replayed after reconnection.

## Guided firmware update

In Settings choose an official firmware ZIP. The app disconnects and stops automatic reconnection. Hold the encoder button while connecting USB for maintenance, confirm the CIRCUITPY mount point, and select the ZIP. The app validates paths/size and runs its trusted bundled updater in dry-run mode; it does not execute an update.sh supplied by the ZIP. After a successful check, click Install the checked firmware. Changing the mount point invalidates the check. The device is rechecked before installation. Eject drives and reconnect normally, then click Connect.

The ZIP must contain exactly one firmware/boot.py plus code.py and its required libraries. Old v1/v1.1 prototype ZIPs have no supported automatic install layout. A failed/interrupted update is not success: stay in maintenance and review/retry before normal use. No root/system-permission changes or automatic CircuitPython flashing occur.

Alternatively ./update.sh --dry-run and ./update.sh forward to ../v2.9/update.sh. Existing vault data, PIN, pairing, preferences and device settings.toml are preserved.

## Reconnection and browser support

Reconnect this Pico automatically starts On. It is armed only after a successful connection, selects a unique match for the same nonempty USB serial, and tries at most five reconnects. Missing/ambiguous serials require manual selection. Manual Disconnect and firmware update disarm it. New sessions drop queued commands and do not resend passwords, changes, restore requests or approvals. Uncertain-action markers remain until checked.

Existing Firefox helpers remain compatible; keep their registered directory and reload temporary add-ons after Firefox restarts. No browser registration is changed by this release. New installations: [Firefox instructions](firefox/README.md). Backup/profiles/wait controls require new capabilities; ordinary supported older-firmware workflows remain available. See [protocol](PROTOCOL.md) and [validation](../v2.9/docs/validation.md).
