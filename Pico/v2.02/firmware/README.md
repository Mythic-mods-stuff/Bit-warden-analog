# Pico vault v2.02 firmware

Full CircuitPython device package for the original Pico, 20x4 LCD, rotary encoder, and SPI SD card. Install using `../update.sh` in maintenance mode.

New: Random in username/password editors. Rotate to select length, click to generate, then select Done and save normally. Generation replaces the current field and guarantees every supported group is represented. Password text remains masked. Hold on the length screen cancels generation without changing the field.

US uses 4–64 characters; German uses 5–64 including German characters. Initial length is 10. Account-name and PIN entry are unchanged.

Only app.py, screens.py, settings.py, and new generator.py differ from v2.01. Unchanged files were copied via commands, not rewritten. Existing vault files and preferences stay compatible. The executable updater skips identical files and does not format or change the SD card.

Read `../docs/v2.02.md` for hardware checks. Host tests passed; this release has not been deployed by the agent.
