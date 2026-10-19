# Firmware host tests

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s v2.2/tests -v
```

Requires host Python and cryptography for the aesio adapter. Tests use temporary dummy files and simulated hardware; they never import the real boot entrypoint normally, access a block device, open the physical Pico's serial port or deploy firmware. Boot-profile tests execute boot.py with mocked hardware modules.

The suite retains the prior crypto, storage, input, HID, maintenance, generator, reset and updater tests. New pairing tests cover physical approval, session-bound authentication, replay rejection, verified encrypted saving, duplicates, layout checks, expiry, cancellation, revocation and failed writes. The separate `companion-app-v0.2/tests` suite checks desktop GTK controls and end-to-end protocol transport.

Hardware acceptance remains necessary; see `../docs/v2.2.md`.
