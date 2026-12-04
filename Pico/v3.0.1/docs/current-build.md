# Current build: v3.0.1 development / companion v0.9

v3.0.1 is copied from the v3.0 development build, which is based on v2.10. Its board target is the Raspberry Pi Pico WH (RP2040) with a 128×64 SH1106 I²C OLED as the only display. This patch moves the text origin one pixel right to correct a slight left shift. The standalone OLED tester has been confirmed working; integrated app acceptance remains pending. Pico 2 WH support is planned as a separate follow-up.

The OLED is configured at I²C address `0x3C` using the existing bus on GP0 SDA and GP1 SCL. The encoder, SD card, vault encryption and USB HID remain part of the design. UI changes simplify navigation, preserve explicit Back options, move keyboard layout to Settings and remove the obsolete Firefox-focus/custom-typing/About flows. Existing vaults must stay readable, with site, username and password preserved during metadata cleanup.

Companion v0.9 is the current compatibility reference; no companion protocol change is intended by the OLED UI redesign. This development folder is not an installation-ready release. No firmware has been installed or published. See [release notes](../README.md), [display contract](display-contract.md), [navigation](ui-navigation.md), [rollback](rollback.md) and [validation](validation.md).
