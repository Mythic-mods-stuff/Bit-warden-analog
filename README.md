# Bit warden analog

Experimental physical password vault for Raspberry Pi Pico, with encrypted microSD storage, rotary encoder input, LCD output, USB HID typing and a Linux desktop companion.

The latest releases are **firmware v2.6** and **companion v0.6**. The current hardware is the original RP2040 Pico with a 20×4 I²C LCD; Pico 2 WH and SH1106 OLED support are planned.

## Repository layout

```text
Pico/
  v1/              Original archived firmware
  v1.1/            Working prototype archive
  v2/ ... v2.6/    Firmware releases, tests, docs and updaters
  experiments/     Early hardware experiments
  legacy/          Earlier firmware, notes and recovery utility
PC/
  v0.1/ ... v0.6/  Companion releases, tests and launchers
```

Release directories keep their own complete files. Older releases remain for reference and fallback. `directory-map.json` maps the original development directory names to this GitHub layout. Machine-local Python environments, caches and runtime credential/authentication files are excluded; CircuitPython `.mpy` libraries are retained.

The organized repository uses different paths from the original development workspace. Existing development paths and Firefox host registrations were preserved on the owner's machine. Use the paths below in a clone of this repository.

## Latest firmware

See [Pico/v2.6/README.md](Pico/v2.6/README.md). Close the companion, hold the encoder button while connecting the Pico to enter maintenance, then:

```sh
cd Pico/v2.6
./update.sh --dry-run
./update.sh
```

The updater verifies changed/new files and skips identical ones. It preserves vault data, PIN and device preferences. Eject visible drives and reconnect normally afterward. Do not format the SD card or reinstall CircuitPython for an ordinary update.

## Latest companion

On Arch Linux, the existing runtime dependencies include Python, GTK4 and PyGObject. The launcher prepares its local environment and pyserial dependency:

```sh
./PC/v0.6/run.sh
```

See [PC/v0.6/README.md](PC/v0.6/README.md). The optional [Firefox helper](PC/v0.6/firefox/README.md) enables password-field focusing when the corresponding Pico setting is On. With the setting Off, combined HID output remains username → Tab → password → Enter. Pairing and physical approval are required for companion actions.

## Validation

v2.6 passed 161 firmware host tests; v0.6 passed 108 companion tests, including GTK tests. The same tests were checked again after reorganizing the repository paths. Hardware confirmation of the new release remains separate; the owner confirmed v2.5.1/v0.5 as working on hardware. See [validation notes](Pico/v2.6/docs/validation.md).

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.6/tests
cd PC/v0.6
./run.sh --help
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests
```

Firmware host tests require the Python cryptography package. Companion tests import the corresponding Pico firmware fixtures through repository-relative paths.

## Security scope

This is an educational prototype. Encrypted storage does not establish resistance to offline guessing of a short PIN or extraction of RP2040 flash. USB HID goes to the focused application; a compromised computer can observe it. SD formatting is not guaranteed forensic erasure. Never commit real PINs, credentials, pairing keys or plaintext exports. Use dummy data for destructive tests. Backup/restore is deferred.
