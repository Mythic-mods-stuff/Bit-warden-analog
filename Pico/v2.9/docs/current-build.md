# Current build: v2.9 / companion v0.9

Copied from v2.8/v0.8. Existing hardware, boot profile, CircuitPython libraries and maintenance updater remain unchanged. New firmware modules add bounded authenticated backup transfers; storage adds staged replacement for PIN rotation/restore. Typing supports nonblocking waits, Shift+Tab and per-entry layout/delay. The companion adds those editors, backup selection, same-serial reconnect and a two-phase guided updater using its own trusted updater script.

No server, cloud service, remote unlock, plaintext credential download or OLED/Pico 2 driver is introduced. Pairing/hardware preferences stay outside backup payloads. The original encryption construction and payload limits remain. New metadata requires v2.9; older companions reject its additional capabilities. See ../README.md and validation.md for limits and physical checks. Source-copy SHA-256 reports are kept locally rather than duplicated in downloads.
