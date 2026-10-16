#!/usr/bin/env python3
"""Vault v1 helper: clear the failed-PIN attempt counter only.
It does not recover/reset the PIN and cannot decrypt vault data.
"""
import argparse
import sys
import time
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print("Missing dependency pyserial. Install: python -m pip install pyserial", file=sys.stderr)
    raise SystemExit(2)


def main():
    parser = argparse.ArgumentParser(description="Reset Pico vault lockout counter (PIN still required).")
    parser.add_argument("--port", help="Serial port, e.g. /dev/ttyACM1")
    parser.add_argument("--baud", type=int, default=115200,
                        help="USB CDC baud setting (default 115200; USB CDC ignores physical baud rate)")
    args = parser.parse_args()
    if not args.port:
        ports = list(list_ports.comports())
        if not ports:
            print("No serial ports found. Check USB cable, boot.py, and CircuitPython.")
            return 1
        print("Detected serial ports:")
        for port in ports:
            print("  {}  {} {}".format(port.device, port.manufacturer or "", port.description or ""))
        print("Run again with --port PORT")
        return 0
    print("This clears failed attempts only. It does NOT bypass the PIN.")
    try:
        with serial.Serial(args.port, args.baud, timeout=0.25, write_timeout=2) as connection:
            time.sleep(0.25)
            connection.reset_input_buffer()
            connection.write(b"PING\n")
            connection.flush()
            response = b""
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                line = connection.readline()
                if line:
                    response = line.strip()
                    if response == b"PONG":
                        break
            if response != b"PONG":
                print("No PONG. Check that this is the Pico USB CDC data port, boot.py is installed, and code.py is running.")
                return 1
            connection.write(b"RESET_LOCKOUT\n")
            connection.flush()
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline:
                line = connection.readline().strip()
                if line:
                    print(line.decode("ascii", errors="replace"))
                    if line.startswith(b"OK "):
                        return 0
                    if line.startswith(b"ERR "):
                        return 1
            print("Timed out waiting for reset response.")
            return 1
    except Exception as exc:
        print("Serial communication failed: {}".format(exc), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
