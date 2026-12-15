# Firmware v3.0.5

This release targets the Raspberry Pi Pico WH (RP2040) and Pico 2 WH (RP2350), with a 128×64 SH1106 I²C OLED as its only display. The owner confirmed v3.0.5 works perfectly on Pico 2 WH running CircuitPython 10.3.2.

v3.0.5 creates the `/sd` mount point if it is missing and includes `sd/.keep` for fresh file-copy installs. This fixes the fresh-install error where the SD card initialized but mount failed because `/sd` did not exist. The standalone OLED tester and the integrated display are confirmed working.

The updater preserves SD data, device settings, PIN, pairing and preferences. PIN entry stays on the Pico; the PC transfers ciphertext only.
