# Firmware host tests

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.8/.venv/bin/python -m unittest discover -s Pico/v2.8/tests
```

Install companion requirements-test.txt in the launcher-created environment first. All inherited tests remain. test_v28.py covers metadata encryption/validation, exact custom output/preflight, cursor editing, folder/favourite indexing, approved writes, failure recovery and remote lock. Tests use dummy storage and mocked hardware. Physical checks are listed in ../docs/validation.md.
