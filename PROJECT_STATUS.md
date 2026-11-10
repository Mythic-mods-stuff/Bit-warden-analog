# Current release status — 10 November 2026

Current releases: firmware [v2.8](Pico/v2.8/README.md), companion [v0.8](PC/v0.8/README.md). See [changelog](CHANGELOG.md), [validation](Pico/v2.8/docs/validation.md) and [publication checks](PUBLICATION.md). The new release adds sequences, folders, favourites, cursor editing and authenticated companion locking, with local PIN unlock retained. Earlier firmware cannot read new metadata snapshots. Publication does not install firmware; hardware acceptance remains outstanding.

The sections below retain the previous status history. Their dated current-release references are historical.

# Project status

Updated 10 November 2026. Read AGENTS.md before coding. Latest firmware: Pico/v2.7.2. Latest companion: PC/v0.7. Publication mapping from the original workspace is recorded in directory-map.json.

## Implemented hardware

Original RP2040 Pico with CircuitPython; 20×4 PCF8574 I2C LCD at 0x27; encoder counts per step 1. LCD SDA/SCL: GP0/GP1. Encoder A/B/button: GP2/GP3/GP4. SPI SD SCK/MOSI/MISO/CS: GP10/GP11/GP12/GP13.

The owner confirmed v2.6/v0.6 running on hardware. Later releases have host validation records and require their own physical acceptance. Pico 2 WH and an I2C OLED are expected; the exact display controller, dimensions, interface and voltage requirements must be confirmed before implementing support.

## Recent releases

- v2.7 / v0.7: connection permissions and pairing guidance, setup checker, persistent coding instructions and reproducible setup notes.
- v2.7.1: optional local Instant typing preference, originally default Off.
- v2.7.2: Instant typing defaults On with no saved preference, preserves explicit Off, and resets to On after factory reset. Invalid/unreadable preference files fall back Off. The preference lives in Pico flash at /vault-typing.json, separate from encrypted SD settings.

Companion v0.7 remains compatible. Its preserved update wrapper targets v2.7; use Pico/v2.7.2/update.sh directly for the latest firmware. No firmware installation or factory reset is implied by publishing these source releases.

## Setup lessons

A new Linux PC needs serial permission setup and a complete logout/login after group changes. A temporary ACL disappears when the port is recreated. Run PC/v0.7/check-setup.sh before diagnosing serial errors as a pairing problem.

Firefox assistance requires both a loaded extension and a native-helper registration on each computer. A missing registration was repaired on the owner's new PC; the owner confirmed assistance working afterward. Temporary Firefox add-ons must be reloaded after browser restart. Keep the registered helper directory in place; copying source alone does not register it.

## Deferred work

Hardware profiles, an OLED simulator/driver, Pico 2 support, encrypted backup/restore, PIN change and a guided first-install workflow remain separate work. Current operation and known security limitations are documented in README.md. Use dummy data and never print real vault/PIN/pairing data during diagnosis.

## Release audit — 9 November 2026

Current releases remain Pico/v2.7.2 and PC/v0.7. The owner cancelled and removed the buzzer experiment; it is not included in the current source.

Current implementation files were checked byte-for-byte against the development workspace. SOURCE_COUNTS.json records per-file physical/nonblank source counts and hashes; README.md summarizes them. Environments, caches and private runtime data are excluded. No firmware or companion implementation changed during this documentation/count audit; prior test results remain historical and no new hardware acceptance is implied.
