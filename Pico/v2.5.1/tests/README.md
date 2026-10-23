# Firmware host tests

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.5.1/tests
```

Requires host cryptography for the aesio adapter. Tests isolate dummy storage and mock hardware; no actual SD or HID writes occur. Retains previous crypto, reset, updater, maintenance, pairing, UI and management tests. New cases cover 512-character budgeting, encrypted roundtrips, streaming output, persisted Firefox preference, one-use focus acknowledgements, timeout/cancellation, no Tab in assisted mode and legacy fallback.

Real hardware acceptance is separate: ../docs/v2.5.md. Desktop/native IPC and Firefox tests are in ../../../PC/v0.5

The v2.5.1 regression restricts the HID module to one-argument next(), matching CircuitPython defaults.
