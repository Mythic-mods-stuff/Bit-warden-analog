# Firmware host tests

Run from project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.4/tests -v
```

Requires host cryptography for the aesio adapter. Dummy files and mocked hardware/keyboard reports are isolated from real SD/USB devices. Existing crypto/storage, updater, maintenance, reset, input/HID, pairing and update tests are retained.

Management tests add authenticated metadata/schema bounds, opaque list/generation handling, selected updates/deletion, full username review, stale request rejection, deliberate approval, delayed HID, no early reports, auto-lock/disconnect/cancellation and uncertain partial output. Real hardware acceptance remains separate in ../docs/v2.4.md.
