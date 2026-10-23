# Firmware host tests

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.3/tests -v
```

Host cryptography supplies the aesio adapter. Tests use temporary dummy files and simulated hardware, never real SD devices or Pico serial ports. Existing crypto/storage, HID, input, maintenance, generator, pairing/reset and updater coverage is retained.

New update tests check physical target selection, opaque tickets, generation/selection binding, replacement-only writes at capacity, unchanged fields, explicit empty usernames, rejection/cancellation/locking, deferred verified writes and lost/stale requests. Real hardware acceptance remains separate; see ../docs/v2.3.md.
