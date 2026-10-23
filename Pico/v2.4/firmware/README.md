# Firmware v2.4

Use ../update.sh explicitly in maintenance. It copies/verifies only changed/new firmware and preserves SD data, PIN, preferences and pairing. Do not overwrite device settings.toml with the release copy.

The original RP2040 Pico, CircuitPython 10.x, 20×4 LCD, encoder and SPI SD remain the target. App.py, companion.py and settings.py changed; management.py is new. Boot.py, code.py, crypto/storage/HID/input and libraries are copied unchanged. No new components are required.

Selected update/delete and delayed HID need physical approval. Metadata API returns site/username only to the paired unlocked host. USB transport remains unencrypted. See ../README.md and ../docs/v2.4.md for install, security limits, host tests and hardware acceptance.
