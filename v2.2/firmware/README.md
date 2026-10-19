# Firmware v2.2

Use the release-root `../update.sh` in maintenance mode. It updates and verifies only differing/new firmware files, leaving SD files and device preferences alone. Do not copy this README or settings.toml over an existing device configuration.

Original RP2040 Pico, CircuitPython 10.x, PCF8574 20×4 LCD, encoder and SPI microSD remain the target. No new components or libraries are required beyond the copied v2.1 runtime. Vault crypto, storage, HID and boot profile are unchanged.

Pairing/save behavior and limitations: `../README.md`. Host protocol: `../../companion-app-v0.2/PROTOCOL.md`. The app cannot read the vault or remotely unlock/type; every new credential requires physical approval. Pairing authenticates requests but does not encrypt USB transport. Full-card factory reset also removes the Pico pairing record.
