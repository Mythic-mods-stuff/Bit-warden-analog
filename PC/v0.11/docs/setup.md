# Setup and connection troubleshooting

These instructions describe the original RP2040 Pico, CircuitPython and native Arch/Omarchy Linux. Run the companion as your normal desktop user. The app and `check-setup.sh` never elevate privileges or change system permissions automatically.

## First PC setup

Install runtime prerequisites if missing:

```sh
sudo pacman -S --needed python python-pip gtk4 python-gobject
```

From the project root:

```sh
./companion-app-v0.11/check-setup.sh
./companion-app-v0.11/run.sh --help
./companion-app-v0.11/run.sh
```

The launcher creates its own `.venv` with system packages enabled and installs pinned pyserial from `requirements.txt` when needed. Do not copy a virtual environment from another PC. GTK and PyGObject come from the OS. The setup checker verifies that GTK 4 and its Python bindings actually import; it never opens a port or reads pairing/vault data.

### GTK 4 / PyGObject import error

If startup ends with `AttributeError: module 'gi' has no attribute 'require_version'`, Python found a `gi` namespace directory but the PyGObject package that provides `require_version()` is missing. On Arch Linux install the OS packages:

```sh
sudo pacman -S --needed gtk4 python-gobject
```

Do not use `pip install gi` or install PyGObject into the companion virtual environment. The venv intentionally shares OS packages for GTK. After installing, close any running companion and run `./companion-app-v0.11/check-setup.sh`, then `./companion-app-v0.11/run.sh` from the project root. If the check still fails, close the app and remove only `companion-app-v0.11/.venv`, then launch again to recreate it; this does not remove vault or pairing files.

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

Do not run the companion as root or use `chmod 666` on ports. A temporary device ACL disappears when a port is recreated. On this PC a device-specific rule at `/etc/udev/rules.d/70-pico-vault-serial.rules` grants the active local user access to Pico serial `E660583883545D31`; it is system configuration, not part of the release or something to copy to another user's machine. The uucp membership also remains configured. Other Linux distributions may use another group such as dialout; follow their instructions.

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
./v2.9/update.sh --dry-run
./v2.9/update.sh
```

For a different mount point:

```sh
./v2.9/update.sh --target /your/CIRCUITPY --dry-run
./v2.9/update.sh --target /your/CIRCUITPY
```

`./companion-app-v0.11/update.sh` forwards the same arguments to the v2.9 updater. The updater only writes changed/new firmware and verifies it. It preserves SD data, PIN, pairing, device settings.toml and preferences. Do not format the card or reinstall CircuitPython for this upgrade. Eject CIRCUITPY and any visible SD drive, unplug, then reconnect normally. If interrupted, stay in maintenance and rerun the updater before normal use.

## Firefox and development checks

The v0.5/v0.6 Firefox helper remains compatible and is copied unchanged. Keep its existing registered directory; do not reinstall it for this update. Reload a temporary extension after a Firefox restart. New installs can follow `../firefox/README.md`; no registration happens automatically.

From the project root, after preparing the companion launcher:

```sh
./companion-app-v0.11/.venv/bin/python -m pip install -r companion-app-v0.11/requirements-test.txt
PYTHONDONTWRITEBYTECODE=1 ./companion-app-v0.11/.venv/bin/python -m unittest discover -s v2.9/tests
PYTHONDONTWRITEBYTECODE=1 ./companion-app-v0.11/.venv/bin/python -m unittest discover -s companion-app-v0.11/tests
```

Host tests require cryptography; GTK tests require an available display. Browser DOM tests additionally require Selenium and Firefox and are separate from the ordinary suite. Never test saves/deletion/reset with real credentials. See the release validation record for actual executed checks.

The v0.11 Settings page additionally offers encrypted backup/restore and a guided firmware ZIP dry run/install workflow. Read ../README.md before using them. Manual update commands target v2.9; no update or backup is sent automatically.
