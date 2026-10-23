# Pico vault v2.01 firmware

Complete CircuitPython package for the original Pico and 20x4 LCD. Built by copying v2 unchanged, then patching only the required files. Read `../docs/v2.01.md` before upgrading. No UF2 update or SD reset is required.

Changed device files: `code.py`, `vault_app/app.py`, `vault_app/board_config.py`, `vault_app/screens.py`, `vault_app/settings.py`. New file: `vault_app/maintenance.py`.

- Normal boot: HID keyboard; both drives hidden.
- Hold the encoder button at power-on: maintenance, with CIRCUITPY available and vault disabled.
- Unlock -> Settings -> SD in maint.: On to also expose the SD card in maintenance. The PC owns SD writes in maintenance; CircuitPython does not write to it.
- Eject both drives before leaving maintenance. Restart without holding the button for the vault.
- Single-field typing sends Enter; combined output sends username, Tab, password, Enter, after confirmation.
- Factory reset still formats the entire SD card, including unrelated files; it also turns maintenance SD access Off. Formatting is not forensic secure erasure.

The code has host tests; deployment and real USB/card verification are pending.
