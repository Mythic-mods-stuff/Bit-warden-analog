# Firmware v2.3

Run ../update.sh explicitly in maintenance mode. It copies and verifies only differing/new firmware; SD data and preferences are not overwritten. Do not copy this README or settings.toml over device preferences.

Original RP2040 Pico, CircuitPython 10.x, 20×4 PCF8574 LCD, encoder and SPI SD remain supported. No new parts or libraries are required. This release changes only vault_app/app.py, companion.py and settings.py from v2.2. Other firmware and the updater are copied unchanged.

Update workflows and limits: ../README.md. Protocol: ../../../PC/v0.3/PROTOCOL.md. Physical approval is required for every add/update; existing credentials cannot be read by the companion. USB transport is unencrypted. Hardware memory and timing acceptance remains necessary.
