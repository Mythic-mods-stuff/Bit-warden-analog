#!/usr/bin/env bash
set -euo pipefail
release_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 - "$release_dir" "$@" <<'PY'
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.PIPE)


def properties(device):
    output = command('udevadm', 'info', '--query=property', '--name', str(device))
    return dict(line.split('=', 1) for line in output.splitlines() if '=' in line)


def verify_target(target, firmware):
    if target.is_symlink() or not target.is_dir():
        raise RuntimeError('CIRCUITPY is missing. Connect the Pico in maintenance mode.')
    mounts = json.loads(command('findmnt', '--json', '--mountpoint', str(target)))['filesystems']
    if len(mounts) != 1:
        raise RuntimeError('Target must be the CIRCUITPY mount itself.')
    mount = mounts[0]
    if Path(mount['target']).resolve() != target.resolve() or 'rw' not in mount['options'].split(','):
        raise RuntimeError('CIRCUITPY is not a writable mount.')
    device = mount['source']
    props = properties(device)
    serial = props.get('ID_USB_SERIAL_SHORT') or props.get('ID_SERIAL_SHORT')
    if props.get('ID_FS_LABEL') != 'CIRCUITPY' or props.get('ID_USB_VENDOR_ID', '').lower() != '239a' or not serial:
        raise RuntimeError('Target is not a CircuitPython CIRCUITPY USB volume.')
    # Known v2/v2.01 maintenance boot profile. Future releases should retain
    # previous supported boot hashes here if their own boot.py changes.
    supported = {digest(firmware / 'boot.py'),
                 '6e03a72c5651385c6e62c2917738f93fb100ff70c16bad462ddc349881a0314a'}
    boot = target / 'boot.py'
    if boot.is_symlink() or not boot.is_file() or digest(boot) not in supported:
        raise RuntimeError('Installed boot.py is unfamiliar. Stop and review before updating.')
    console_found = False
    for tty in Path('/dev').glob('ttyACM*'):
        try:
            tty_props = properties(tty)
        except subprocess.CalledProcessError:
            continue
        tty_serial = tty_props.get('ID_USB_SERIAL_SHORT') or tty_props.get('ID_SERIAL_SHORT')
        if tty_serial == serial:
            console_found = True
            break
    if not console_found:
        raise RuntimeError('Pico console not found. Reconnect while holding the encoder button.')
    return device, serial


def firmware_files(firmware):
    # Deliberately exclude settings.toml, README, SD files, counters, reset
    # markers, and the maintenance preference. Never mirror/delete a drive.
    paths = [firmware / 'boot.py', firmware / 'code.py', firmware / 'sd' / '.keep']
    for folder in ('vault_app', 'lib'):
        root = firmware / folder
        if not root.is_dir() or root.is_symlink():
            raise RuntimeError('Release package is incomplete: ' + folder)
        for path in root.rglob('*'):
            if path.is_symlink():
                raise RuntimeError('Release package contains a symlink.')
            if path.is_file() and path.suffix in ('.py', '.mpy') and '__pycache__' not in path.parts:
                paths.append(path)
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise RuntimeError('Missing release file: ' + path.name)
    # Dependencies first; boot changes next; application entry point last.
    return sorted(paths, key=lambda path: (2 if path.name == 'code.py' and path.parent == firmware else
                                          1 if path.name == 'boot.py' and path.parent == firmware else 0,
                                          path.relative_to(firmware).as_posix()))


def build_plan(firmware, target):
    planned = []
    for source in firmware_files(firmware):
        relative = source.relative_to(firmware)
        destination = target / relative
        for ancestor in [destination] + list(destination.parents):
            if ancestor == target:
                break
            if ancestor.is_symlink():
                raise RuntimeError('Target contains a symlink: ' + str(relative))
        if destination.exists() and not destination.is_file():
            raise RuntimeError('Target path is not a file: ' + str(relative))
        expected = digest(source)
        if not destination.exists() or digest(destination) != expected:
            planned.append((source, destination, expected))
    return planned


def install_file(source, destination, expected):
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, prefix='.vault-update-', delete=False) as handle:
            temporary = Path(handle.name)
            with source.open('rb') as reader:
                shutil.copyfileobj(reader, handle)
            handle.flush()
            os.fsync(handle.fileno())
        if digest(temporary) != expected:
            raise RuntimeError('Copy verification failed: ' + destination.name)
        os.replace(temporary, destination)
        temporary = None
        if digest(destination) != expected:
            raise RuntimeError('Installed file verification failed: ' + destination.name)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(release, argv):
    parser = argparse.ArgumentParser(description='Update a Pico in maintenance mode; copy only changed firmware.')
    parser.add_argument('--target', type=Path,
                        default=Path('/run/media') / getpass.getuser() / 'CIRCUITPY',
                        help='CIRCUITPY mount path')
    parser.add_argument('--dry-run', action='store_true', help='list changes without writing')
    args = parser.parse_args(argv)
    target = args.target.absolute()
    firmware = release / 'firmware'
    identity = verify_target(target, firmware)
    plan = build_plan(firmware, target)
    print(f'{len(plan)} changed/new firmware file(s). Vault data and preferences are preserved.')
    for source, destination, expected in plan:
        print(('Would update: ' if args.dry_run else 'Updating: ') + source.relative_to(firmware).as_posix(), flush=True)
        if not args.dry_run:
            if verify_target(target, firmware) != identity:
                raise RuntimeError('Connected device changed. Stop and reconnect the original Pico.')
            install_file(source, destination, expected)
    if not args.dry_run:
        os.sync()
        if verify_target(target, firmware) != identity:
            raise RuntimeError('Device changed before final verification.')
        for source in firmware_files(firmware):
            if digest(source) != digest(target / source.relative_to(firmware)):
                raise RuntimeError('Final firmware verification failed.')
        print('Update verified. Eject CIRCUITPY and any visible SD drive, then unplug.')
        print('Reconnect without holding the encoder button to run the vault.')


if __name__ == '__main__':
    try:
        main(Path(sys.argv[1]), sys.argv[2:])
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print('Update stopped: ' + str(exc), file=sys.stderr)
        print('Do not run the vault after a partial update. Stay in maintenance and retry.', file=sys.stderr)
        sys.exit(1)
PY
