# Pico Vault Companion v0.1

Native Python/GTK 4 desktop prototype for Arch Linux. It detects CircuitPython Pico serial ports, connects on request, and displays firmware version, normal mode, and current locked/unlocked status. The device remains usable without the app.

This version has no credential fields, password-reading endpoint, remote unlock, HID trigger, credential upload, browser integration, or bulk export. No PIN or credential is entered into or stored by this app. Communication is unpaired public status information only; USB identifiers and the handshake are discovery checks, not authenticated device identity.

## Launch

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.1"
./run.sh
```

A local `.venv/` has been prepared with pyserial 3.5. On another checkout, the launcher creates it with system-site packages and installs the pinned `requirements.txt` dependency if needed. It does not install packages system-wide. GTK 4 and Python GObject bindings are provided by Arch; both were already available on this development PC. If absent on another PC, install `gtk4 python-gobject` with the package manager before running.

Preview without opening a serial port:

```sh
./run.sh --demo
```

The demo button changes only simulated displayed status. It does not unlock or contact any device.

## Connect your vault

The app requires the prepared `../../Pico/v2.1/` firmware for its normal-mode USB CDC data interface. Firmware v2.02 has no companion interface. No new hardware, CircuitPython upgrade, SD reset, new PIN, or vault migration is needed.

1. Connect the original Pico in maintenance mode by holding the encoder button while connecting USB, then release it.
2. From the project root run `./v2.1/update.sh`. It copies only changed/new firmware and verifies it. It does not change vault data or preferences.
3. Eject CIRCUITPY and any visible SD drive, unplug, and reconnect normally without holding the button. A full power reconnect is required because `boot.py` changes USB interfaces.
4. Run this app, choose the detected Pico, then click Connect. Port numbering is not assumed.
5. Unlock/lock using the Pico. The app updates status automatically. During long PIN checks or saves, it may display Waiting and Unknown instead of stale status.

Normal v2.1 mode has HID plus a CDC data port, with both storage drives hidden and the REPL console disabled. Maintenance retains CIRCUITPY, optional SD access, and the console; the companion data interface is disabled there. Close serial-console programs before connecting the companion. Opening the wrong/maintenance port cannot make the device execute a supported credential operation because none exists in this protocol.

On this PC the user is already in `uucp`. If another Arch user cannot open the serial port, check group membership and device permissions; sign out/in after an approved group change. Do not run the app as root or change all serial devices to world-writable.

## Files

- `run.sh`: local-environment launcher.
- `requirements.txt`: pinned Python serial dependency.
- `vault_companion/ui.py`: GTK window and main-thread event handling.
- `vault_companion/device.py`: Pico discovery and background connection worker.
- `vault_companion/protocol.py`: strict bounded framing, response validation and two allowed request types.
- `tests/`: protocol, simulated firmware, real pyserial/pseudoterminal and GTK widget tests.
- `PROTOCOL.md`: v1 status protocol and permission boundary.

## Verification

16 desktop tests passed, including 6 GTK widget tests using the available display without presenting a window. The serial integration test connects actual pyserial to a temporary pseudoterminal running the device protocol. The firmware suite has 85 passing host tests. No test opened the physical Pico's serial port, changed SD data, or deployed firmware.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Tests use the sibling v2.1 firmware source for end-to-end protocol checks. GTK tests skip when GTK or a display is unavailable. The existing firmware crypto tests use the host's `cryptography` package; that is not a desktop-app runtime dependency.

Hardware acceptance remains pending: CDC enumeration on the actual Pico, correct device detection, status during real KDF work, USB removal/reconnection, unchanged HID behavior, and auto-lock while connected.

## Troubleshooting

- **No Pico serial port:** connect normally after installing v2.1. An older normal-mode build exposes no CDC port.
- **No status reply:** leave maintenance, close consoles, and check firmware version. Status responses can wait behind a long device operation.
- **Cannot open port:** check serial permissions or another app holding the port.
- **Waiting / Unknown:** lock status is stale; the app keeps trying without assuming the vault is unlocked.
- **USB connection lost:** reconnect the cable, Refresh, then Connect again. No automatic reconnect or background probing of ports is performed.
- **Unexpected response:** disconnect. The app rejects malformed, unsupported, oversized, and credential-bearing responses instead of displaying arbitrary incoming text.

No status logs, credential database, settings export, local web server, browser plugin, or network service is created. Dependency installation may access the package index on first launch; normal operation uses only local USB.
