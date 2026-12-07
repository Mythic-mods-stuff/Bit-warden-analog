#!/usr/bin/env bash
set -euo pipefail
app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd -- "$app_dir"
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv --system-site-packages .venv
fi
if ! .venv/bin/python -c 'import serial' >/dev/null 2>&1; then
    .venv/bin/python -m pip install --requirement requirements.txt
fi
.venv/bin/python -m vault_companion.gtk_check
.venv/bin/python -m vault_companion.port_access
exec .venv/bin/python -m vault_companion "$@"
