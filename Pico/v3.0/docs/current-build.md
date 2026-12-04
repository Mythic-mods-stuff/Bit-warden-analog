# Current build: v3.0 development / companion v0.9

v3.0 is a development copy based on v2.10. Its board target is the Raspberry Pi Pico WH (RP2040) with a 128×64 SH1106 I²C OLED as the only display. The 20×4 LCD is no longer part of the target design. The standalone OLED tester has been confirmed working; the integrated app remains subject to hardware acceptance. Pico 2 WH support is planned as a separate follow-up.

The OLED is configured at I²C address `0x3C` using the existing bus on GP0 SDA and GP1 SCL. The encoder, SD card, vault encryption and USB HID remain part of the design. UI changes simplify navigation, preserve explicit Back options, move keyboard layout to Settings and remove the obsolete Firefox-focus/custom-typing/About flows. Existing vaults must stay readable, with site, username and password preserved during metadata cleanup.

Companion v0.9 is the current compatibility reference; no companion protocol change is intended by the OLED UI redesign. This development folder is not an installation-ready release. No firmware has been installed or published. See [release notes](../README.md), [display contract](display-contract.md), [navigation](ui-navigation.md), [rollback](rollback.md) and [validation](validation.md).
