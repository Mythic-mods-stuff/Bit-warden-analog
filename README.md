# Bit warden analog

A physical password vault built around a Raspberry Pi Pico WH, rotary encoder, microSD card and 128×64 SH1106 I²C OLED. Credentials stay encrypted on the Pico's SD card and are typed over USB as keyboard input. The Linux desktop companion supports approved credential actions.

**Current firmware: [v3.0.4](Pico/v3.0.4/README.md)** · **Companion: [v0.12](PC/v0.12/README.md)**

**[Download Firmware-v3.0.4.zip](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/download/release-v3.0.4-v0.12-source-r1/Firmware-v3.0.4.zip)** · **[Download Companion-v0.12.zip](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/download/release-v3.0.4-v0.12-source-r1/Companion-v0.12.zip)**

Extract both downloads into the same folder so their `Bit-warden-analog` directories merge. These are CircuitPython source and a Linux Python/GTK application, not UF2 or Windows installers. Every preserved version is in [GitHub Releases](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases); each release also includes GitHub's complete source archives and separate named component downloads.

## Current firmware

Batches seven fixed-width OLED label updates into one manual refresh to avoid visible line-by-line updates while clearing stale pixels. The batched refresh has not yet been checked on hardware. Automated tests were not run for this patch; use the version validation guide before relying on it. Read [firmware instructions](Pico/v3.0.4/README.md), [validation status](Pico/v3.0.4/docs/validation.md) and [rollback notes](Pico/v3.0.4/docs/rollback.md) before updating. Publishing source does not install firmware on a device.

The OLED/Pico WH build preserves the simpler UI: visible menu options, explicit Back choices, masked secrets and keyboard layout in Settings. Pico 2 WH support is separate work. The app is companion v0.12; with v3.0+ firmware, use its basic username, password and User + Pass actions. The app no longer includes folder/favourite controls or a Firefox extension.

## Hardware and wiring

The current firmware targets the Raspberry Pi Pico WH (RP2040). OLED: VCC→3V3, GND→GND, SDA→GP0, SCL→GP1 (address 0x3C). The rotary encoder uses GP2/GP3/button GP4; SPI microSD uses GP10 SCK, GP11 MOSI, GP12 MISO and GP13 CS. These are GPIO numbers, not physical header pins. Review the module's voltage requirements before wiring. Older LCD releases remain preserved in the release history.

## Start the companion on Linux

Install system dependencies and prepare the companion environment from the extracted repository root:

```sh
./PC/v0.12/install-deps.sh
./PC/v0.12/check-setup.sh
./PC/v0.12/run.sh
```

The installer supports apt, dnf/yum, pacman, zypper, apk, xbps and emerge. It installs Python/GTK/PyGObject/Polkit, creates the app environment, installs pyserial and applies the existing Pico-specific serial permission helper when needed. Run the companion as your normal desktop user. See [setup and troubleshooting](PC/v0.12/docs/setup.md).

## Pair the computer

1. Connect the Pico normally and unlock it on-device.
2. Open **Settings → Companion PC → Pair computer** on the Pico, then choose Pair this computer in the app.
3. Compare the six-digit codes, select **Approve** on the Pico and click. Pairing does not unlock the vault.

If the Pico remembers a different computer, use **Forget paired PC** on the Pico and pair again. See the [companion protocol and usage guide](PC/v0.12/README.md).

## Update the Pico

Close the companion. Hold the encoder button while connecting USB to enter maintenance mode. From this folder, preview the update and then install:

```sh
./Pico/v3.0.4/update.sh --dry-run
./Pico/v3.0.4/update.sh
```

Use `--target /your/CIRCUITPY` for a different mount. The updater verifies the maintenance target, copies only changed firmware files and verifies installed bytes. It preserves the PIN, SD contents, pairing, preferences and device `settings.toml`. Do not format the SD card for an update. Read the selected firmware's rollback notes before downgrading; newer vault metadata may not be readable by older firmware.

## Compatibility and validation

Companion v0.12 is the compatibility reference. The OLED firmware's local Type actions and basic companion username/password/User + Pass actions are supported. Custom typing sequences and Firefox focus are not part of the v3.0 UI. PIN entry and vault unlock stay on the Pico; the companion does not download stored passwords or vault keys.

Use dummy credentials and a spare SD card for acceptance. Current firmware validation and outstanding hardware checks are listed in [Pico/v3.0.4/docs/validation.md](Pico/v3.0.4/docs/validation.md). Firmware release history and compatibility summaries are in [CHANGELOG.md](CHANGELOG.md). Historical releases preserve their own hardware target and instructions.

## Repository layout

```text
Pico/v3.0.4/   Current firmware, libraries, tests and instructions
PC/v0.12/      Current desktop companion and setup/recovery guidance
tools/        Release tooling and line-count generator
```

## Lines of code

Current firmware **v3.0.4** and companion **v0.12**. Counts include every tracked project source file once by path, including comments and blank lines.

| Part | Files | Lines |
|---|---:|---:|
| Pico firmware | 25 | 2,875 |
| Desktop companion | 15 | 2,358 |
| Setup and update scripts | 6 | 441 |
| Tests | 27 | 5,173 |
| Release tooling and CI | 3 | 377 |
| **Total project code** | **76** | **11,224** |

**Application code subtotal:** 5,233 lines across firmware and desktop companion.

Counts use Python, JavaScript, shell and workflow YAML files from the current checkout. Documentation, JSON manifests, bundled third-party libraries/binary .mpy files, environments, caches and previous release versions are excluded. Setup scripts include each shipped copy of the trusted firmware updater.

This table is generated by `python3 tools/source_counts.py --write`. Stage new source files before regenerating it. GitHub Actions refreshes it on `main` and checks it on pull requests; release preparation/publishing rejects stale counts.
