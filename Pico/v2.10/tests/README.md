# Firmware host tests

From the development workspace:

```sh
PYTHONDONTWRITEBYTECODE=1 ./companion-app-v0.8/.venv/bin/python -m unittest discover -s v2.10/tests
```

This uses the existing test environment with cryptography installed. Tests use dummy data and temporary files. All inherited tests are retained. The copied tests cover the existing v2.9 features; they do not yet specifically check the v2.10 LCD layout. See ../docs/validation.md for release validation status and hardware acceptance.
