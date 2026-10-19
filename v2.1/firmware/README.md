# Pico vault v2.1 firmware

Full device package for the original RP2040 Pico, LCD, encoder and SPI SD adapter. This release adds only the optional desktop status connection.

Normal mode: HID keyboard plus CDC data; console and USB drives hidden. Maintenance: console plus CIRCUITPY and the existing optional SD drive; companion data disabled and vault closed.

Device information and lock status are the only allowed replies. USB status polling does not keep the vault unlocked or invoke credential operations. Existing PIN, encrypted snapshots, settings, Random editing, Enter-terminated HID, and full-SD reset remain compatible.

Use `../update.sh` in maintenance, eject, then cold-reconnect normally. Read `../docs/v2.1.md` and `../../companion-app/README.md`. Local tests passed; hardware testing is pending.
