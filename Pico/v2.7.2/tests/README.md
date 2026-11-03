# Firmware host tests

From the project root, use the existing companion v0.7 environment with requirements-test.txt installed:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.7/.venv/bin/python -m unittest discover -s Pico/v2.7.2/tests
```

Tests use dummy storage and mocked hardware. All earlier tests are retained. test_v271.py checks default-on behavior and explicit saved Off, persisted toggling, malformed/uncommitted preference handling, all local output modes, USB/character preflight, Firefox restrictions and unchanged companion approval. The inherited reset test now also enables the preference and verifies reset restores On. Hardware acceptance remains separate.
