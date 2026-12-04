# v3.0.4 validation status

v3.0.4 is a development build. The standalone OLED tester has been confirmed working on the user's display. v3.0.3's fixed-width redraw removed the right-edge residual pixels, but the owner observed visible line-by-line refresh. Automatic refresh is now disabled, and the driver requests one refresh after updating all seven labels. This batched refresh has not yet been checked on hardware. The inherited seven-row rendering, credential-label alignment and typing fixes have not been comprehensively checked on hardware. Pico 2 WH support has not been implemented or tested.

No v3.0.4 firmware tests have been run. The inherited host suite contains legacy character-LCD driver tests; those tests do not validate the SH1106 driver or OLED layouts. Add focused OLED tests and complete host validation before preparing an installable release.

## Hardware checks required

On the existing Pico WH, confirm cold boot and I²C detection at address `0x3C` with the OLED on GP0 SDA and GP1 SCL. Review every screen for correct orientation, all seven text rows, bottom-edge artifacts, clipping/wrapping, stale pixels and aligned selection labels. Check encoder rotation/click/hold behavior, explicit Back choices, the unlock-only hint and simultaneous menu options.

With dummy credentials and a spare SD card, validate first-use PIN creation, unlock, legacy import, existing-vault compatibility, credential add/view/edit/delete, keyboard-layout switching from Settings, custom auto-lock interval, pairing and approval, recovery, SD maintenance access, destructive confirmations and all success/error/progress screens. Confirm PINs and passwords stay masked. Type username, password and User + Pass locally into a scratch editor with the expected keyboard layout. Repeat basic typing through companion v0.9; custom sequence and Firefox-assisted typing are intentionally unsupported. Check normal completion, unsupported-character rejection, USB disconnection and HID failure behavior; partial typing must be reported without destroying the unlocked session. Verify old credential site/username/password values remain available after the metadata migration.

Check maintenance-mode boot and updater dry-run before any install. Preserve PIN, SD contents, pairing, preferences and device settings. Do not test destructive or recovery flows against the only copy of a real vault. Record exact checks and results here before calling v3.0.4 hardware-accepted.
