#!/usr/bin/env bash
set -euo pipefail
app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$app_dir"
exec python3 - <<'PY'
import os
from pathlib import Path
import shutil
import sys

print('Pico Vault Companion v0.11 setup check (read-only; no serial commands sent)')
print('Python:', sys.version.split()[0])
for command in ('python3', 'udevadm', 'findmnt'):
    print(command + ':', shutil.which(command) or 'missing')
try:
    import grp
    import pwd
    account = pwd.getpwuid(os.getuid())
    group = grp.getgrnam('uucp')
    effective = group.gr_gid in os.getgroups() or group.gr_gid == os.getegid()
    configured = account.pw_name in group.gr_mem or account.pw_gid == group.gr_gid
    print('uucp: configured=' + str(configured) + ', active in this process=' + str(effective))
    if configured and not effective:
        print('Log out of the desktop completely and log back in; replugging alone is insufficient.')
    elif not configured and not effective:
        print('Arch/Omarchy: see docs/setup.md for uucp setup and the required desktop logout.')
except (ImportError, KeyError, OSError):
    print('uucp group unavailable; use your distribution serial-access instructions.')
ports = sorted(Path('/dev').glob('ttyACM*')) + sorted(Path('/dev').glob('ttyUSB*'))
if not ports:
    print('No serial ports found. Check the data cable and connect the Pico in normal mode.')
for port in ports:
    print(str(port) + ': current user read/write access=' + str(os.access(port, os.R_OK | os.W_OK)))
try:
    from vault_companion.gtk_check import diagnose
    gtk_error = diagnose()
except (ImportError, OSError) as exc:
    gtk_error = str(exc)
if gtk_error:
    print('GTK 4/PyGObject: unavailable')
    print(gtk_error)
else:
    print('GTK 4/PyGObject: available')
print('The launcher prepares its own pyserial environment. See docs/setup.md for full setup.')
print('This checks access permissions only; it does not prove a port is free or the Pico is responding.')
PY
