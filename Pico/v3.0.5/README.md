# Pico Vault v3.0.5

v3.0.5 continues the SH1106 128×64 I²C OLED redesign and supports the Raspberry Pi Pico WH (RP2040) and Pico 2 WH (RP2350). The OLED is the only supported display; the 20×4 character LCD is not part of this hardware target.

This patch ensures the `/sd` mount-point directory exists before mounting the SPI SD card and packages `firmware/sd/.keep` so a fresh CircuitPython filesystem receives the directory during installation. It fixes the Pico 2 WH fresh-install failure where SD initialization succeeded but mounting reported “Mount point directory missing.” The owner confirms v3.0.5 works perfectly on the Pico 2 WH. It retains v3.0.4 OLED rendering and fixed-width redraw. If USB HID fails mid-send, the UI reports that some text may have been sent and keeps the vault unlocked.

## Display and controls

The OLED connects over I²C at address `0x3C`: SDA to GP0 and SCL to GP1. Connect VCC to 3V3 and GND to GND. The rotary encoder, SPI SD card and USB keyboard output retain their existing connections.

The UI shows several menu options together, omits most section headings and position counters, and keeps the click/hold hint only on the unlock screen. Seven complete text rows fit without clipping. Menu choices use a fixed two-character marker gutter. Menu Back remains an explicit option. PINs and passwords stay masked; safety confirmations and pairing approvals remain explicit.

The main menu is Credentials, Settings and Lock. Credentials combines saved entries and Add credential, with its filter option labeled Categories. Folders, favourites, Firefox-focus controls, custom typing and About/device-information screens are removed. Keyboard layout selection is in Settings. Companion typing supports username, password and User + Pass; custom sequence and Firefox-assisted typing are not supported.

## Firmware and compatibility

v3.0.5 preserves the existing encrypted vault data, PIN, pairing and preferences. The updater copies only changed/new firmware files and verifies installed bytes; it does not format or mirror/delete the device filesystem. Read [current build](docs/current-build.md), [display contract](docs/display-contract.md), [UI navigation](docs/ui-navigation.md), [rollback](docs/rollback.md) and [validation](docs/validation.md) before updating. Publication does not install firmware on a device.

From the extracted repository root, preview and install in maintenance mode:

```sh
./Pico/v3.0.5/update.sh --dry-run
./Pico/v3.0.5/update.sh
```

Use `--target /your/CIRCUITPY` for a different mount. Do not format the SD card for an update. Read the rollback notes before downgrading.
