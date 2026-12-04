# Firmware v3.0.3 (development)

This development firmware targets the Raspberry Pi Pico WH (RP2040) and a 128×64 SH1106 I²C OLED as its only display. The OLED uses I²C address `0x3C` on GP0 (SDA) and GP1 (SCL). The 20×4 character LCD is not required. Pico 2 WH support is planned separately.

The standalone OLED tester has confirmed display output. This version limits OLED output to seven complete text rows, aligns menu labels with a two-character marker gutter, and fixes the local typing action. HID errors now report possible partial output without automatically locking the vault. Integrated behavior still needs full hardware validation. Do not use the release updater to install this development build until [validation](../docs/validation.md) is complete and a release package is prepared. Preserve existing SD data, device settings and flash preferences. PIN entry stays on the Pico; the PC transfers ciphertext only.
