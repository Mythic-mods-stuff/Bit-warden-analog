# Firmware host tests

From the development workspace:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.9/.venv/bin/python -m unittest discover -s Pico/v2.9/tests
```

This uses the existing test environment with cryptography installed; a new companion v0.9 environment can be prepared with run.sh --help and requirements-test.txt. Tests use dummy data and temporary files. All inherited tests are retained. test_v29.py adds staged-replacement interruption/recovery, PIN change, old-backup/new-PIN separation, bounded waits, cancellation, profiles and timing tests. See ../docs/validation.md for exact results and hardware acceptance.
