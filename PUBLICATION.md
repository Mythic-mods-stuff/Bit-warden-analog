# Published-layout validation — 3 November 2026

This update publishes firmware v2.7, v2.7.1 and v2.7.2 plus companion v0.7 into the existing Pico/ and PC/ repository layout. Existing releases were preserved. Each new release was made by copying its previous published release and applying only the changed/added files from the corresponding development release. Required path adaptations are limited to new documentation, companion fixture imports and its updater wrapper.

The original development workspace is not rearranged. directory-map.json records the mapping. New copy manifests were recalculated against the actual published-layout files; older version-specific comparison documents remain historical. Original source releases retain their own development-layout comparisons.

## Executed checks in a clean checkout

- Latest firmware: 174 tests passed in 40.085 seconds.
- Companion v0.7 with its original v2.7 fixtures: 115 tests passed in 54.827 seconds, including GTK tests.
- Companion v0.7 against v2.7.2: 115 tests passed in 56.113 seconds, including GTK tests. No skipped tests were reported in these runs.
- The launcher built a new local environment, installed pyserial 3.5 and passed --help. Tests used cryptography 50.0.2 and system GTK/PyGObject.
- Shell syntax checks, firmware updater --help, companion updater --help and the read-only setup checker passed. The wrapper resolves to Pico/v2.7/update.sh as designed; latest firmware installation must use Pico/v2.7.2/update.sh directly.
- Current README/release documentation links resolved. New releases were checked for runtime/private artifacts and common private-key/GitHub-token patterns before staging. No credentials or runtime pairing records are included; environments/caches are excluded.
- Deployed firmware Python/.mpy files match the local development releases byte-for-byte. Existing Firefox helper implementation is unchanged; browser DOM tests were not rerun. No browser registration or live Pico firmware was modified for publication.

Inherited GTK/PyGObject deprecation warnings remain non-fatal. Host tests and published source do not establish hardware acceptance of each new firmware release. See each release's README and validation record.

## Reproduce latest compatibility check

After preparing PC/v0.7/.venv and installing PC/v0.7/requirements-test.txt as shown in README.md, run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.7/.venv/bin/python - <<'PY'
from pathlib import Path
import sys
import unittest
root = Path.cwd()
sys.path.insert(0, str(root / 'Pico/v2.7.2/tests'))
import test_vault
assert Path(sys.modules['vault_app.app'].__file__).resolve().is_relative_to(root / 'Pico/v2.7.2')
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover(str(root / 'PC/v0.7/tests')))
raise SystemExit(not result.wasSuccessful())
PY
```

The explicit preload ensures the companion suite exercises v2.7.2 rather than its preserved original v2.7 firmware fixture. Tests use dummy temporary data and simulated USB; do not connect a real vault to reproduce the automated checks.
