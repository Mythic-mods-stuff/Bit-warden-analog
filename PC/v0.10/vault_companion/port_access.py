import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


RULES = Path('/etc/udev/rules.d')


def pico_ports():
    from serial.tools import list_ports
    found = []
    for port in list_ports.comports():
        description = str(getattr(port, 'product', '') or getattr(port, 'description', '') or '')
        if getattr(port, 'vid', None) == 0x239A and 'pico' in description.lower():
            found.append(port)
    return found


def run_privileged(*args, input_text=None):
    if not shutil.which('pkexec'):
        raise RuntimeError('pkexec is unavailable; install polkit or configure serial access for your desktop user.')
    return subprocess.run(['pkexec', *args], input=input_text, text=True, capture_output=True, check=True)


def grant_port_access(port):
    serial = str(getattr(port, 'serial_number', '') or '')
    device = Path(str(getattr(port, 'device', '') or ''))
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,128}', serial):
        raise RuntimeError('The connected Pico has no usable USB serial number for automatic permission setup.')
    if not re.fullmatch(r'tty(?:ACM|USB)[0-9]+', device.name):
        raise RuntimeError('The Pico serial device path is not a supported Linux tty path.')
    rule_path = RULES / ('70-pico-vault-' + serial + '.rules')
    rule = ('SUBSYSTEM=="tty", ENV{ID_VENDOR_ID}=="239a", '
            'ENV{ID_SERIAL_SHORT}=="' + serial + '", TAG+="uaccess"\n')
    run_privileged('/usr/bin/tee', str(rule_path), input_text=rule)
    run_privileged('/usr/bin/udevadm', 'control', '--reload-rules')
    run_privileged('/usr/bin/udevadm', 'trigger', '--action=change', '--subsystem-match=tty',
                   '--sysname-match=' + device.name)
    run_privileged('/usr/bin/udevadm', 'settle', '--timeout=5')


def ensure_access():
    ports = pico_ports()
    if not ports:
        return
    for port in ports:
        path = str(port.device)
        if os.access(path, os.R_OK | os.W_OK):
            continue
        try:
            grant_port_access(port)
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            print('Pico port access setup: ' + str(exc), file=sys.stderr)
            continue
        if os.access(path, os.R_OK | os.W_OK):
            print('Pico serial access enabled for ' + path + '.')
        else:
            print('Pico permission rule installed. Replug the Pico if access is still denied.', file=sys.stderr)


if __name__ == '__main__':
    try:
        ensure_access()
    except Exception as exc:
        print('Pico port access check failed: ' + str(exc), file=sys.stderr)
