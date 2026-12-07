#!/usr/bin/env bash
set -euo pipefail
app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$app_dir"

if [[ "$(id -u)" -eq 0 ]]; then
    printf '%s\n' 'Run this script as your desktop user, not as root.' >&2
    exit 1
fi

if command -v sudo >/dev/null 2>&1; then
    root_cmd=(sudo)
    sudo -v
elif command -v doas >/dev/null 2>&1; then
    root_cmd=(doas)
else
    printf '%s\n' 'Install sudo or doas, then rerun this script as your desktop user.' >&2
    exit 1
fi

if command -v pacman >/dev/null 2>&1; then
    "${root_cmd[@]}" pacman -S --needed --noconfirm python python-pip python-gobject gtk4 polkit
elif command -v apt-get >/dev/null 2>&1; then
    "${root_cmd[@]}" apt-get update
    "${root_cmd[@]}" apt-get install -y python3 python3-venv python3-pip python3-gi gir1.2-gtk-4.0 libgtk-4-1 policykit-1
elif command -v dnf >/dev/null 2>&1; then
    "${root_cmd[@]}" dnf install -y python3 python3-pip python3-gobject gtk4 polkit
elif command -v yum >/dev/null 2>&1; then
    "${root_cmd[@]}" yum install -y python3 python3-pip python3-gobject gtk4 polkit
elif command -v zypper >/dev/null 2>&1; then
    "${root_cmd[@]}" zypper --non-interactive install python3 python3-pip python3-gobject-Gtk4 gtk4 polkit
elif command -v apk >/dev/null 2>&1; then
    "${root_cmd[@]}" apk add python3 py3-pip py3-gobject3 gtk4.0 polkit
elif command -v xbps-install >/dev/null 2>&1; then
    "${root_cmd[@]}" xbps-install -Sy python3 python3-pip python3-gobject gtk4 polkit
elif command -v emerge >/dev/null 2>&1; then
    "${root_cmd[@]}" emerge --ask=n dev-lang/python dev-python/pip dev-python/pygobject x11-libs/gtk+:4 sys-auth/polkit
else
    printf '%s\n' 'Unsupported package manager. Supported Linux managers: pacman, apt, dnf, yum, zypper, apk, xbps-install and emerge.' >&2
    exit 1
fi

if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv --system-site-packages .venv
fi
.venv/bin/python -m pip install --requirement requirements.txt
.venv/bin/python -m vault_companion.gtk_check

if .venv/bin/python -c 'from serial.tools import list_ports; raise SystemExit(0 if any(getattr(port, "vid", None) == 0x239A and "pico" in str(getattr(port, "product", "") or getattr(port, "description", "")).lower() for port in list_ports.comports()) else 1)'; then
    .venv/bin/python -m vault_companion.port_access
else
    printf '%s\n' 'No supported Pico serial port is connected. Reconnect it and start run.sh; serial access will be checked then.'
fi

printf '%s\n' 'Dependencies are ready. Start the companion with ./run.sh as your normal desktop user.'
