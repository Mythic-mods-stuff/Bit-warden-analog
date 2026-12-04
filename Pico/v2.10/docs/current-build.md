# Current build: v2.10 / companion v0.9

Copied from v2.9. Existing RP2040 hardware, boot profile, CircuitPython libraries and maintenance updater remain unchanged. The LCD shows as many menu choices as fit, groups secondary credential/settings actions, and uses consistent encoder controls. PINs and passwords remain masked, and dangerous actions retain a separate confirmation step. The maintenance updater defaults to the current username's CIRCUITPY mount. Companion v0.9 receives the same v2.9 capability set.

No server, cloud service, remote unlock, plaintext credential download or OLED/Pico 2 driver is introduced. Pairing/hardware preferences stay outside backup payloads. The original encryption construction and payload limits remain. v2.10 reports the existing v2.9 capabilities to companion v0.9. UI behavior still needs acceptance on the physical LCD. See ../README.md and validation.md for limits and remaining checks.
