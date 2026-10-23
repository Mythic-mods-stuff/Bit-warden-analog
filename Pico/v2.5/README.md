# Pico Vault v2.5

New release copied from v2.4. Earlier releases remain available. Target: original RP2040 Pico, CircuitPython 10.x, current LCD, encoder and SD adapter. No new hardware is needed. Firmware has not been deployed automatically.

## Changes

- Random usernames/passwords and field editors support up to **512 characters**, using characters supported by the selected US/DE keyboard layout.
- Keyboard reports are generated incrementally to avoid allocating a large report list.
- Unlocked Settings → **Firefox focus: Off/On** controls optional browser-aware combined typing. Default is Off; factory reset returns it to Off.
- Off: **username → Tab → password → Enter**, including standalone Pico use.
- On: companion v0.5 and its Firefox add-on confirm the username field, then select the closest suitable password input before password output. There is no Tab fallback. Standalone combined typing requests the companion/add-on instead. Single-field typing remains available.

512 is a conservative limit for the current file format, not a measured absolute hardware maximum. Both fields at 512 fit the existing 8192-byte plaintext budget even when supported characters need six-byte JSON escapes; the next power, 1024, would exceed that budget in this case. All entries share that budget, with at most 24 entries. A full vault can reject another large entry. Hardware heap, SD and USB acceptance remain necessary.

## Upgrade

Back up your existing dummy vault before testing. Close older companion instances. Hold the encoder button while connecting the Pico, then release to enter maintenance:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.5"
./update.sh --dry-run
./update.sh
```

The updater copies and verifies only changed/new firmware; unchanged files are skipped. It preserves PIN, SD contents, pairing and device preferences. Do not copy the release settings.toml over your device preferences. Eject visible drives, unplug and reconnect normally. Start the matching companion:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.5/run.sh"
```

For Firefox-aware typing, follow [Firefox setup](../../PC/v0.5/firefox/README.md), then enable Firefox focus on the unlocked Pico. No add-on or native host has been installed automatically. Pairing remains compatible, but v0.5 requires the new v2.5 capabilities.

## Security and limits

All typing still requires explicit action and physical approval for companion requests. The countdown gives you time to focus the username field. Firefox checks the focused window/tab, original URL, visible writable inputs, same form, maxlength and ambiguity. It does not inspect field values. Commands to the helper contain identifiers and lengths, never credential strings. Credentials are still delivered by USB HID.

This cannot work on every website: frames, shadow DOM, custom widgets, multi-page logins, ambiguous password fields and changed/hidden fields can be rejected. Stay in the selected window throughout typing. Focus checks have timing gaps; a compromised host or page can still capture output. The helper is not an authentication boundary against a compromised PC. Losing focus/helper after username output can leave partial text; inspect the page before retrying. Enter remains automatic after password output.

The authenticated protocol and encrypted SD format are retained. Existing short-PIN/offline guessing, extractable RP2040 flash, maintenance and forensic-erasure limitations remain. Longer generated passwords do not strengthen the vault PIN. No bulk password-read endpoint was added. Full-card factory reset remains destructive and unchanged except that it also disables Firefox focus.

## Acceptance and rollback

See [acceptance checklist](docs/v2.5.md) and [test commands](tests/README.md). 147 firmware tests, 100 companion tests, 8 real Firefox DOM tests and browser background checks passed; see [validation record](docs/validation.md). Host tests do not establish real Pico memory/timing behavior.

Previous firmware only accepts fields up to 64 characters. After storing longer fields, do not roll back directly: first shorten/remove those entries using v2.5, or explicitly restore a compatible backup. Old firmware ignores the new Firefox preference and uses Tab again.
