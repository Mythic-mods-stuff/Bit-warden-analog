# v3.0.1 validation status

v3.0.1 is a development build. The standalone OLED tester has been confirmed working on the user's display. The one-pixel text-origin adjustment has not yet been checked on hardware. The complete application, menu layout and operational flows also need acceptance. Pico 2 WH support has not been implemented or tested.

No v3.0.1 firmware tests have been run. The inherited host suite contains legacy character-LCD driver tests; those tests do not validate the SH1106 driver or OLED layouts. Add focused OLED tests and complete host validation before preparing an installable release.

## Hardware checks required

On the existing Pico WH, confirm cold boot and I²C detection at address `0x3C` with the OLED on GP0 SDA and GP1 SCL. Review every screen for correct orientation, all eight text rows, clipping/wrapping, stale pixels and readable selection markers. Check encoder rotation/click/hold behavior, explicit Back choices, the unlock-only hint and simultaneous menu options.

With dummy credentials and a spare SD card, validate first-use PIN creation, unlock, legacy import, existing-vault compatibility, credential add/view/edit/delete, keyboard-layout switching from Settings, custom auto-lock interval, pairing and approval, recovery, SD maintenance access, destructive confirmations and all success/error/progress screens. Confirm PINs and passwords stay masked. Verify old credential site/username/password values remain available after the metadata migration.

Check maintenance-mode boot and updater dry-run before any install. Preserve PIN, SD contents, pairing, preferences and device settings. Do not test destructive or recovery flows against the only copy of a real vault. Record exact checks and results here before calling v3.0.1 hardware-accepted.
