# Firmware v2.5

Use ../update.sh in maintenance; it copies/verifies changed/new files only and preserves device data/preferences. Do not replace device settings.toml manually.

The target remains the original Pico with CircuitPython 10.x, current LCD, encoder and SD. Random/edit limits are 512, keyboard output streams, and optional Firefox-aware combined typing requires companion v0.5 plus its helper. See ../README.md for installation and security limits, and ../docs/v2.5.md for hardware acceptance. The helper preference defaults Off and is separate from the unchanged encrypted vault format.
