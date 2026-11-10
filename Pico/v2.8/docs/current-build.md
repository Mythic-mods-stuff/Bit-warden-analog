# Current build: v2.8 / companion v0.8

Base: firmware v2.7.2 and companion v0.7. The existing Pico/LCD/encoder/SD wiring, CircuitPython libraries, USB boot profile and updater are retained. No additional hardware is needed.

New entry metadata is optional and encrypted within the vault payload. It is available to authenticated catalogue requests only while unlocked; passwords are never returned in that catalogue. Remote writes and typing retain physical approval. Lock alone needs authenticated pairing without fresh approval and also works while already locked. PIN entry remains on-device.

The companion accepts the previous capability list for basic operations and the v2.8 list for new controls. Use matching releases for all new features. New metadata makes a saved snapshot incompatible with earlier firmware parsers; this is not a cryptographic key change. See [rollback](rollback.md), [validation](validation.md) and [release usage](../README.md).

Nothing in this build deploys firmware, changes browser registration or publishes source automatically.
