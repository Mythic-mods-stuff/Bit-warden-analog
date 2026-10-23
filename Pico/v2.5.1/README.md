# Pico Vault v2.5.1 — typing compatibility fix

Fixes the shared local/companion typing driver introduced in v2.5. CircuitPython's default configuration supports next(iterator) without the CPython default argument. The old driver used next(iterator, None), raising TypeError before output and reaching the generic SD/storage error screen.

Only firmware vault_app/hid.py and the version in vault_app/settings.py changed from v2.5. All other firmware was copied unchanged. The driver now catches StopIteration explicitly and retains streaming output, cancellation, layout checks and automatic Enter. No companion update or re-pairing is needed; keep companion v0.5.

## Install

Close the companion and put the Pico in maintenance by holding the encoder button while connecting USB. Release the button, then run:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.5.1"
./update.sh --dry-run
./update.sh
```

The updater verifies and copies only changed/new firmware. From a complete v2.5 installation, only hid.py and settings.py should be updated. PIN, credentials, SD files, pairing and preferences are preserved. No reinstall, format or reset is required.

Eject visible drives, unplug/reconnect normally, and test a dummy username, password and combined output locally and through companion v0.5. For ordinary Tab behavior, leave Firefox focus Off. If On, combined typing still requires the Firefox helper and companion.

## Verification

The restricted-next regression reproduces failure on the v2.5 driver and passes with this fix, including both keyboard layouts, all three modes and exhausted/empty output. The complete firmware host suite has 148 passing tests. Physical-device confirmation remains necessary. No hardware firmware was deployed automatically.

All other v2.5 features, setup requirements and limitations remain: see ../v2.5/README.md. In particular older releases cannot read fields longer than 64 characters, and browser-assisted typing does not guarantee every website.
