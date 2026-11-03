#!/usr/bin/env bash
set -euo pipefail
helper_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 - "$helper_dir" <<'PY'
import json
import os
from pathlib import Path
import sys
root = Path(sys.argv[1])
directory = Path.home() / '.mozilla' / 'native-messaging-hosts'
directory.mkdir(mode=0o700, parents=True, exist_ok=True)
path = directory / 'pico_vault_focus.json'
value = {'name': 'pico_vault_focus', 'description': 'Pico Vault focus-only helper', 'path': str(root / 'native_host.py'), 'type': 'stdio', 'allowed_extensions': ['pico-vault-focus@local']}
if path.is_symlink():
    raise SystemExit('Refusing a symlink host manifest')
if path.exists():
    existing = json.loads(path.read_text())
    if existing != value:
        raise SystemExit('A different native host is registered. Review it before replacing it.')
else:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as handle:
        json.dump(value, handle, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
print('Registered focus-only Firefox native host. Load firefox/manifest.json through about:debugging next.')
PY
