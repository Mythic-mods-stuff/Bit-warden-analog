# Pico vault v2.0 review firmware

All new device code is in this directory: `code.py`, `boot.py`, and `vault_app/`. `lib/` retains the verified CircuitPython library bundle; `settings.toml` is empty.

Read `../docs/current-build.md` before installation. The code is locally tested but has not been deployed or hardware-verified.

- Normal boot hides CIRCUITPY and CDC. Hold the encoder button while powering up for maintenance access; the vault is disabled in maintenance.
- Single-field output includes Enter. Combined output is username, Tab, password, Enter. Each send still requires confirmation.
- Factory reset reformats the ENTIRE SPI-connected SD card, including unrelated files, and then prompts for a new PIN. It is not forensic secure erasure.
- Encryption executes on the Pico. The SD card holds authenticated ciphertext and public metadata.
- Original v1.1 fallback: `../baseline/v1.1/`.

Do not copy this build onto the Pico until the owner authorizes deployment.
