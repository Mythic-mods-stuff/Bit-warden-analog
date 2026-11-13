# Bit warden analog

A physical password vault built around a Raspberry Pi Pico, a rotary encoder, a 20×4 I²C LCD and a microSD card. Credentials are encrypted on the Pico, stored on the SD card, and typed over USB as keyboard input. A Linux desktop companion provides browsing, editing and optional Firefox field focusing.

**Latest firmware: [v2.9](Pico/v2.9/README.md)** · **Latest companion: [v0.9](PC/v0.9/README.md)**

**[Download firmware v2.9](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/download/release-v2.9-v0.9/Firmware-v2.9.zip)** · **[Download companion v0.9](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/download/release-v2.9-v0.9/Companion-v0.9.zip)**

Every release has separate, clearly named firmware and companion ZIPs with start guides. Extract both into the same location so their Bit-warden-analog folders merge. These are CircuitPython firmware source and a Linux Python/GTK app. **[Every previous version is available in Releases](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases)**. The original Source code ZIP/tar.gz remains available for the complete tagged tree and tests. See the [changelog](CHANGELOG.md) for changes.

## What it does

- Unlock locally with a 6–10 digit PIN; configure automatic locking.
- Store up to 24 credentials, subject to the 8,192-byte total plaintext payload limit. Site names allow 32 characters; usernames and passwords allow up to 512 each.
- Type a username, password, or username → Tab → password → Enter using US or German ISO keyboard mappings.
- Generate passwords, add/edit/delete entries, and retain two alternating verified encrypted snapshots.
- Pair one computer. The companion can list site names/usernames and request credential changes or typing, with fresh physical approval on the Pico. Remote unlock and stored-password download are not implemented.
- Save per-entry typing sequences, folders and favourites; move the Pico editor cursor to insert or delete in place.
- Lock the Pico from the paired companion, including during pending actions.
- Export encrypted backups and restore them with physical approval and the backup PIN on the Pico; change the live PIN without resetting entries.
- Add Wait/Shift+Tab steps, per-entry layout/delay, guided firmware updates and bounded same-serial reconnect without action replay.
- Optionally use a Firefox helper to focus the intended password field for combined typing.

## What changed recently

| Release | Changes |
|---|---|
| [Firmware v2.9](Pico/v2.9/README.md) / [Companion v0.9](PC/v0.9/README.md) | Encrypted backup/restore, PIN changes, Wait/Shift+Tab, typing profiles, guided updater and safe reconnect. |
| [Firmware v2.8](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.8-v0.8-source-r2) / [Companion v0.8](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.8-v0.8-source-r2) | Custom typing sequences, folders, favourites, Pico cursor editing and companion locking. |
| [Firmware v2.7.2](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.7.2-v0.7/Pico/v2.7.2/README.md) | Instant typing defaults **On** when no preference is saved. An explicitly saved Off choice is preserved. |
| [Firmware v2.7.1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.7.1-v0.7/Pico/v2.7.1/README.md) | Introduced Settings → Instant typing to skip the local “Send to focused app” confirmation. |
| [Firmware v2.7](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.7-v0.7/Pico/v2.7/README.md) | Clearer LCD pairing rejection and retry guidance. |
| [Companion v0.7](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.7-v0.7/PC/v0.7/README.md) | Better serial-permission, new-PC and physical-pairing guidance; read-only setup checker and setup documentation. |

**Instant typing affects local selections only.** Companion typing still requires physical approval. With Instant typing On, focus the destination before selecting a local typing action; legacy output still ends with Enter. Custom sequences emit only their listed steps, including Enter only if explicitly added. Toggle the setting Off to restore confirmation. Missing preference data defaults On, malformed/unreadable data falls back Off, and factory reset restores On.

## Hardware and wiring

The implemented hardware is the original **RP2040 Raspberry Pi Pico** with a **20×4 PCF8574 I²C LCD at address 0x27**, rotary encoder with push button, and SPI microSD module. Pico 2 WH and OLED support are planned; this release does not include their drivers or a tested migration procedure.

| Signal | Pico GPIO |
|---|---|
| LCD SDA / SCL | GP0 / GP1 |
| Encoder A / B / button | GP2 / GP3 / GP4 |
| SD SCK / MOSI / MISO / CS | GP10 / GP11 / GP12 / GP13 |

These are GPIO numbers, not physical header pin numbers. Check power, pull-ups and signal-voltage requirements against the actual modules before wiring. The software table is not a complete electrical schematic.

## Run the companion on Arch / Omarchy

Download/extract the repository or clone it, then work from the repository root. This repository is currently private, so cloning/downloading requires access.

```sh
git clone https://github.com/Mythic-mods-stuff/Bit-warden-analog.git Bit-warden-analog
cd Bit-warden-analog
sudo pacman -S --needed python python-pip gtk4 python-gobject
./PC/v0.9/check-setup.sh
./PC/v0.9/run.sh
```

The launcher creates a local virtual environment and installs pyserial. The setup checker does not open serial ports, change permissions or read secrets. Run the companion as your normal desktop user.

If serial access is denied and your account is not in `uucp`:

```sh
sudo usermod -aG uucp "$USER"
```

**Log out of the desktop completely and log back in.** Replugging the Pico or opening a terminal does not update an old session's groups. If membership is already active, inspect device ownership/ACLs rather than repeatedly adding the group. See [setup and troubleshooting](PC/v0.9/docs/setup.md) for full instructions and other Linux distributions. Do not run the companion as root or make serial ports world-writable.

## Pair the computer

1. Connect the Pico in normal mode, connect in the companion, and unlock the Pico locally.
2. On the Pico open **Settings → Companion PC → Pair computer**, then click **Pair this computer** in the app.
3. Compare the six-digit codes. If they match, turn the encoder until **>Approve** is selected and **short-click**. Reject is selected initially; holding rejects.
4. Return to the Pico's main menu. In Credentials, select an entry to reveal typing/deletion controls. Use Edit for new or changed credentials.

If the Pico remembers an old PC but the new PC has no matching record, choose **Forget paired PC** on the Pico, confirm, then pair again. This preserves the vault and PIN. A closed/expired pairing window must be reopened before retrying. Pairing persists across restarts; it does not unlock the vault.

## Update an existing Pico vault

Close the companion. Hold the encoder button while connecting the Pico, then release it to enter maintenance. Mount CIRCUITPY if necessary. From the repository root:

```sh
./Pico/v2.9/update.sh --dry-run
./Pico/v2.9/update.sh
```

For another mount location:

```sh
./Pico/v2.9/update.sh --target /your/CIRCUITPY --dry-run
./Pico/v2.9/update.sh --target /your/CIRCUITPY
```

The default target is `/run/media/user/CIRCUITPY`. The updater verifies the maintenance target, copies only changed/new firmware, skips identical files, and verifies the installed bytes. It preserves SD data, PIN, pairing, preferences and device `settings.toml`. Eject visible drives, unplug, then reconnect without holding the button.

Use **Pico/v2.9/update.sh** or the matching **PC/v0.9/update.sh** wrapper. **Older firmware cannot read snapshots once new entry metadata is saved**; read the [rollback limits](Pico/v2.9/docs/rollback.md) before downgrading. Do not format the SD or reinstall CircuitPython for an ordinary update. If interrupted, remain in maintenance and rerun the update before normal use.

These updaters are for existing supported vault installations. A universal first-install wizard, automated CircuitPython flashing and support for other operating systems are future work.

## Optional Firefox assistance

For a new native Linux Firefox setup, register the helper explicitly:

```sh
./PC/v0.9/firefox/install-host.sh
```

In Firefox open `about:debugging#/runtime/this-firefox`, select **Load Temporary Add-on**, and load `PC/v0.9/firefox/manifest.json`. Refresh the login page, enable **Settings → Firefox focus: On** on the Pico, and request combined typing through the companion. Focus the username input before the approval delay expires.

Temporary add-ons must be loaded again after Firefox restarts. The native-helper registration persists. Keep the registered helper directory in place; the installer refuses to overwrite a different existing registration. An existing compatible v0.5/v0.6/v0.7 helper need not be reinstalled merely for a firmware update.

Custom sequences require Firefox focus Off; the helper remains available for existing combined typing. The helper selects fields without reading credential values. Ambiguous forms, iframes and unsupported pages can fail; assisted typing stops rather than silently falling back to Tab. See [Firefox instructions and limitations](PC/v0.9/firefox/README.md).

## Tests and validation

The development build passed **197 firmware tests** and **147 companion tests against v2.9**, including GTK tests. Host tests use dummy data, mocked hardware and temporary files. Hardware acceptance remains separate. See [firmware validation](Pico/v2.9/docs/validation.md).

From the repository root:

```sh
./PC/v0.9/run.sh --help
./PC/v0.9/.venv/bin/python -m pip install -r PC/v0.9/requirements-test.txt
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.9/.venv/bin/python -m unittest discover -s Pico/v2.9/tests
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.9/.venv/bin/python -m unittest discover -s PC/v0.9/tests
```

The companion fixtures target v2.9. Browser DOM tests are a separate Selenium/Firefox suite.

## Repository layout

```text
Pico/v2.9/     Current firmware, bundled libraries, tests and usage docs
PC/v0.9/       Current companion, Firefox helper and setup instructions
tools/         Release tooling and its tests
README.md      Setup and usage
CHANGELOG.md   Current and previous release changes
AGENTS.md      Development instructions
RELEASING.md   Future release workflow
```

Main keeps only the current firmware and companion. Every preserved numbered version is listed in [Releases](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases): 17 firmware versions and 12 companion versions across 20 compatible bundles. Old code remains preserved by release tags; there are no archive branches. Release pages offer separate firmware/app ZIPs for easy installation, alongside GitHub's complete source archives. The latest release adds encrypted backup/restore and PIN changes; **hardware acceptance with dummy data on a spare card is still pending**, including near-capacity memory/latency checks. Retain a known-good off-card backup and read the recovery instructions before use.

The source remains in complete version directories; Python environments, caches and runtime credential/pairing records are excluded. See [development instructions](AGENTS.md) and [release workflow](RELEASING.md). Pico 2/OLED support remains future work.

## Lines of code

Current firmware **v2.9** and companion **v0.9**. Counts include every tracked project source file once by path, including comments and blank lines.

| Part | Files | Lines |
|---|---:|---:|
| Pico firmware | 25 | 2,925 |
| Desktop companion | 14 | 2,422 |
| Firefox extension | 2 | 100 |
| Firefox native helper | 1 | 75 |
| Setup and update scripts | 6 | 398 |
| Tests | 30 | 5,522 |
| Release tooling and CI | 3 | 372 |
| **Total project code** | **81** | **11,814** |

**Application code subtotal:** 5,522 lines across firmware, companion, extension and native helper.

Counts use Python, JavaScript, shell and workflow YAML files from the current checkout. Documentation, JSON manifests, bundled third-party libraries/binary .mpy files, environments, caches and previous release versions are excluded. Setup scripts include each shipped copy of the trusted firmware updater.

This table is generated by `python3 tools/source_counts.py --write`. Stage new source files before regenerating it. GitHub Actions refreshes it on `main` and checks it on pull requests; release preparation/publishing rejects stale counts.

## Data and security scope

The Pico derives encryption/authentication keys from the PIN and a random salt using PBKDF2-HMAC-SHA256 with 4,000 iterations. It encrypts the complete credential/settings payload using AES-256-CTR with a fresh random IV per snapshot and authenticates ciphertext plus metadata with HMAC-SHA256. Alternating SD snapshots are verified after writing; they are not an off-card backup. While unlocked, plaintext credentials and keys are present in Pico RAM.

This is an educational prototype. Short PINs remain vulnerable to offline guessing; physical RP2040 flash/RAM extraction is not prevented. USB transport is unencrypted, and a compromised computer can observe typed credentials. HID follows host focus. Deleted entries can remain in the previous encrypted snapshot, and formatting is not guaranteed forensic erasure. Never commit real PINs, passwords, pairing keys or plaintext exports. Use dummy data for destructive tests.

A graphical OLED interface, Pico 2 support and a polished first-install experience remain future work. Backups stay encrypted and retain their original PIN after a live PIN change. Interrupted PIN changes/restores require explicit recovery; new wait/profile metadata is not readable by v2.8. Read [v2.9 recovery and compatibility instructions](Pico/v2.9/README.md).
