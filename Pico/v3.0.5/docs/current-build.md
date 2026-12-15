# Current build: v3.0.5 / companion v0.12

v3.0.5 creates the `/sd` mount point when missing and packages `firmware/sd/.keep`, fixing fresh Pico 2 WH installs where SD mount failed after the card initialized. The owner reports this version works perfectly on a Pico 2 WH running CircuitPython 10.3.2. The earlier card initialization reported `card.count()` as 123596800; the failure was the absent mount-point directory. OLED behavior carries forward from v3.0.4.

The target boards are Pico WH (RP2040) and Pico 2 WH (RP2350), using a 128×64 SH1106 OLED on I²C address `0x3C`, SDA GP0 and SCL GP1. The updater preserves SD data, settings, PIN, pairing and preferences. See [display contract](display-contract.md), [navigation](ui-navigation.md), [rollback](rollback.md) and [validation](validation.md).

Companion v0.12 is the current compatibility reference. It supports basic username, password and User + Pass actions; PIN entry and vault unlock stay on the Pico. Publication does not install firmware or change device data.
