# Pico Vault Companion v0.12

Companion v0.12 Removes folder and favourite controls plus the bundled Firefox extension/native helper. The credential list is a simple alphabetical list with search. Legacy folder/favourite metadata is ignored by the UI and left unchanged on the Pico. Use the current OLED firmware v3.0.4 for basic companion actions; older v2.9 firmware remains compatible for its supported features. Starting the app does not flash hardware.

## Run and edit

Close older instances, then run ./install-deps.sh once, followed by ./check-setup.sh and ./run.sh. The installer supports apt, dnf/yum, pacman, zypper, apk, xbps and emerge. It installs OS-level Python/GTK/PyGObject/polkit dependencies, creates the app's .venv and installs pyserial. If a Pico is connected, it invokes the existing device-specific permission helper. See [setup](docs/setup.md) for supported package managers and serial permissions. Never run the companion as root.

The installer targets major Linux package managers; it does not support Windows, macOS or declarative NixOS configuration. Do not install `gi` or PyGObject with pip. If you installed OS packages while the companion was open, close it and start it again.

Custom typing sequences remain available with compatible firmware. Build steps using the picker or enter tokens such as `username, enter, wait:2, password, enter`; `shift_tab` moves backwards. Set the Wait seconds control before adding a Wait step. There may be 1–12 steps, at least one username/password step and at most 60 seconds of waits; each wait is 1–30 whole seconds. No Enter is added implicitly.

The entry layout defaults to the Pico's global layout. Check Override starting delay for this entry to set 0–30 seconds; uncheck to inherit the companion focus delay. Profile settings also apply to standalone output, whose inherited delay is zero. Metadata saves still need physical approval and are encrypted on the SD card. Long output can be stopped by auto-lock or physical input.

## Backup and restore

Settings → Back up encrypted vault opens a local save dialog, then requires approval on the unlocked Pico. Only an encrypted, authenticated version-2 snapshot is downloaded. The app never gets its plaintext passwords or PIN. Store backups outside the source checkout and retain their original PIN; short PINs remain vulnerable to offline guesses.

Settings → Restore encrypted backup works on a paired Pico, including while locked or with a replacement empty card. It replaces all entries/vault settings: approve on the Pico and enter the backup PIN there. The Pico authenticates/decrypts before staging verified replacement writes and finishes locked. Wrong PINs are throttled. Pairing and hardware preferences stay unchanged. On a new/unpaired Pico, create an empty vault and pair first, then restore. Original version-1 files require the existing legacy import instead.

Old backups keep their old PIN after a live PIN change. Change PIN itself is only in Pico Settings and verifies current/new/confirmation values locally. See [recovery and rollback](../v2.9/README.md). If an outcome is uncertain, inspect the Pico before acknowledging or repeating; no action is replayed after reconnection.

## Guided firmware update

In Settings choose an official firmware ZIP. The app disconnects and stops automatic reconnection. Hold the encoder button while connecting USB for maintenance, confirm the CIRCUITPY mount point, and select the ZIP. The app validates paths/size and runs its trusted bundled updater in dry-run mode; it does not execute an update.sh supplied by the ZIP. After a successful check, click Install the checked firmware. Changing the mount point invalidates the check. The device is rechecked before installation. Eject drives and reconnect normally, then click Connect.

The ZIP must contain exactly one firmware/boot.py plus code.py and its required libraries. Old v1/v1.1 prototype ZIPs have no supported automatic install layout. A failed/interrupted update is not success: stay in maintenance and review/retry before normal use. No root/system-permission changes or automatic CircuitPython flashing occur.

Alternatively ./update.sh --dry-run and ./update.sh forward to ../v3.0.4/update.sh. Existing vault data, PIN, pairing, preferences and device settings.toml are preserved.

## Reconnection and supported features

Reconnect this Pico automatically starts On. It is armed only after a successful connection, selects a unique match for the same nonempty USB serial, and tries at most five reconnects. Missing/ambiguous serials require manual selection. Manual Disconnect and firmware update disarm it. New sessions drop queued commands and do not resend passwords, changes, restore requests or approvals. Uncertain-action markers remain until checked.

Firefox integration is removed from this version. Existing native-host registrations are left untouched; remove them manually only if no longer needed. Backup/profiles/wait controls require matching firmware capabilities. See [protocol](PROTOCOL.md).
