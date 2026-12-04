# Pico Vault v3.0.3 (development)

v3.0.3 continues the SH1106 128×64 I²C OLED redesign for the Raspberry Pi Pico WH (RP2040). The OLED remains the only display; the 20×4 character LCD is not part of this hardware target. Pico 2 WH support is planned separately and is not included in this work.

The standalone OLED tester has confirmed display output. v3.0.3 inherits v3.0.2's bottom-row, menu alignment and typing fixes. It keeps all OLED labels at fixed width, including trailing spaces, so shorter replacement text redraws the previous full label area and addresses right-edge pixel remnants seen in the integrated app. The redraw fix needs hardware confirmation. If USB HID fails mid-send, the UI reports that some text may have been sent and keeps the vault unlocked. Treat this folder as a development build: do not install it on a vault device until the checks in [validation](docs/validation.md) are complete and a release is explicitly prepared.

## Display and controls

The OLED connects over I²C at address `0x3C`, sharing the Pico's existing I²C bus: SDA to GP0 and SCL to GP1. Connect the display's VCC to 3V3 and GND to GND. The rotary encoder remains the navigation input. The SPI microSD card and USB keyboard output retain their existing connections.

The simplified UI is designed for the 128×64 panel: show several menu choices together, omit most section headings and position counters, and keep the click/hold hint only on the unlock screen. Seven complete text rows fit without clipping. Menu choices use a fixed two-character marker gutter so their labels align. Menu Back remains an explicit option. PINs and passwords stay masked; safety confirmations and pairing approvals remain explicit.

The planned main menu is Credentials, Settings and Lock. Credentials combines saved entries and Add credential, with its filter option labeled Categories. Folders, favourites, Firefox-focus controls, custom typing and the About/device-information screens are removed from the planned v3.0 UI. Keyboard layout selection moves into Settings, and supported layouts remain changeable there. Companion typing supports username, password and User + Pass; custom sequence and Firefox-assisted typing are not supported by this firmware UI.

## Firmware and compatibility

The firmware is being adapted from v2.10. The intended target is the existing Pico WH running CircuitPython, with OLED display support and the existing encoder, SD and USB HID behavior. Pico 2 WH support is a later task. Existing vaults must remain readable; opening a vault should preserve credential site, username and password while dropping retired per-entry UI/typing metadata only as specified by the migration implementation.

No device installation, SD formatting, GitHub publication or Pico 2 WH implementation is implied by this development snapshot. Read [current build](docs/current-build.md), [display contract](docs/display-contract.md), [UI navigation](docs/ui-navigation.md), [rollback](docs/rollback.md) and [validation](docs/validation.md) before hardware use. Companion compatibility remains based on the v2.9/v0.9 protocol until a separate companion release is prepared.
