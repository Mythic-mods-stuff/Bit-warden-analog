# Setup and connection troubleshooting

These instructions describe the Pico, CircuitPython and Linux. Run the companion as your normal desktop user. `install-deps.sh` uses sudo/doas to install OS packages and may use Polkit to add device-specific access to the connected Pico serial port. The app itself never runs as root.

## First PC setup

Install prerequisites and prepare the companion environment with:

```sh
./PC/v0.12/install-deps.sh
```

The installer supports apt (Debian/Ubuntu), dnf/yum (Fedora/RHEL), pacman (Arch), zypper (openSUSE), apk (Alpine), xbps (Void) and emerge (Gentoo). It installs Python, GTK 4, PyGObject and Polkit using the detected package manager, creates the companion virtual environment and installs pyserial. If a supported Pico is connected, it runs the existing Pico-specific permission helper. It does not set world-writable serial permissions or change browser registrations.

From the project root, check setup and start the app:

```sh
./PC/v0.12/check-setup.sh
./PC/v0.12/run.sh --help
./PC/v0.12/run.sh
```

The launcher creates its own `.venv` with system packages enabled and installs pinned pyserial from `requirements.txt` when needed. Do not copy a virtual environment from another PC. GTK and PyGObject come from the OS. The setup checker verifies that GTK 4 and its Python bindings actually import; it never opens a port or reads pairing/vault data.

### GTK 4 / PyGObject import error

If startup ends with `AttributeError: module 'gi' has no attribute 'require_version'`, Python found a `gi` namespace directory but the PyGObject package that provides `require_version()` is missing. On Arch Linux install the OS packages:

```sh
sudo pacman -S --needed gtk4 python-gobject
```

Do not use `pip install gi` or install PyGObject into the companion virtual environment. The venv intentionally shares OS packages for GTK. After installing, close any running companion and run `./PC/v0.12/check-setup.sh`, then `./PC/v0.12/run.sh` from the project root. If the check still fails, close the app and remove only `PC/v0.12/.venv`, then launch again to recreate it; this does not remove vault or pairing files.

## Serial access denied

On Arch/Omarchy serial ports are normally owned by `root:uucp`. Inspect:

```sh
id
id "$USER"
ls -l /dev/ttyACM*
```

If your account is missing from uucp, run:

```sh
sudo usermod -aG uucp "$USER"
```

Save your work, log out of the desktop completely, and log back in. Close/reopen the companion. Opening another terminal or unplugging the Pico does not activate supplementary group membership in an existing desktop session. `id` shows this process's active groups; `id "$USER"` shows configured account membership. The companion distinguishes configured-but-inactive membership from missing membership. If uucp is already effective, inspect device ownership/ACLs and your distribution's serial policy rather than repeatedly adding the group.

Do not run the companion as root or use `chmod 666` on ports. A temporary device ACL disappears when a port is recreated. The installer can create a device-specific udev rule for the connected Pico serial number; that rule is system configuration, not part of the release. Other Linux distributions may use another group such as dialout; follow their instructions.

## Pairing on a new computer

1. Connect the Pico normally, without holding its button. Open one companion instance and connect to the listed Pico.
2. Unlock with the encoder on the Pico. The companion cannot unlock it remotely.
3. If the Pico still remembers another computer but this PC has no matching record, choose Settings → Companion PC → Forget paired PC and confirm on the Pico. This removes pairing, preserving vault entries and PIN. A new PC alone is not a reason to reset the vault.
4. On the Pico open Settings → Companion PC → Pair computer. Then click Pair this computer in the app while the window is open.
5. Compare the six-digit codes. If they match, turn the encoder until `>Approve` is selected and give a short click. Reject is selected initially; holding the button rejects even when Approve is selected. Reject mismatched codes.
6. Return the Pico to its main menu. Pairing persists across restarts. A closed/expired window must be reopened before retrying. A rejected attempt must also be restarted; the app does not retry it automatically.

Pairing records are in `~/.config/pico-vault-companion/` with a private directory and files. Do not post, commit or print their contents. Losing the host record requires pairing again; it does not destroy the SD vault. If the PC record exists but the Pico no longer recognizes it, use the same physical replacement workflow.

## Other connection problems

- No device: check the USB data cable, power, and normal boot mode; reconnect and allow device discovery to refresh.
- Port disappeared: select the newly discovered device and reconnect deliberately.
- Port busy: close other companion versions, serial monitors and editors holding the port. Permissions alone cannot fix a busy port.
- Maintenance mode: eject visible drives and reconnect without holding the button before using the companion.
- Waiting for reply: the Pico may be checking a PIN or saving. Missing replies do not prove the cable or firmware is wrong.
- Unknown typing/save/delete outcome: inspect the Pico and destination application before acknowledging. Never blindly retry an uncertain action or remove its check marker to bypass the reminder.

## Firmware update

Close the companion. Hold the encoder button while connecting the Pico, then release it. Mount CIRCUITPY if your desktop does not mount it automatically. From the project root:

```sh
./Pico/v3.0.4/update.sh --dry-run
./Pico/v3.0.4/update.sh
```

For a different mount point:

```sh
./Pico/v3.0.4/update.sh --target /your/CIRCUITPY --dry-run
./Pico/v3.0.4/update.sh --target /your/CIRCUITPY
```

`./PC/v0.12/update.sh` forwards the same arguments to the v3.0.4 updater. The updater only writes changed/new firmware and verifies it. It preserves SD data, PIN, pairing, device settings.toml and preferences. Do not format the card or reinstall CircuitPython for this upgrade. Eject CIRCUITPY and any visible SD drive, unplug, then reconnect normally. If interrupted, stay in maintenance and rerun the updater before normal use.

## Development checks

Firefox integration is not bundled with v0.12. Any previously registered native host is outside this version and is left unchanged.

From the project root, after preparing the companion launcher:

```sh
./PC/v0.12/.venv/bin/python -m pip install -r PC/v0.12/requirements-test.txt
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.12/.venv/bin/python -m unittest discover -s Pico/v3.0.4/tests
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.12/.venv/bin/python -m unittest discover -s PC/v0.12/tests
```

Host tests require GTK and an available display. Never test saves/deletion/reset with real credentials. See the release validation record for actual executed checks.

The v0.12 Settings page offers encrypted backup/restore and a guided firmware ZIP dry run/install workflow when supported firmware is connected. Read ../README.md before using them. Manual update commands target v3.0.4; no update or backup is sent automatically.
