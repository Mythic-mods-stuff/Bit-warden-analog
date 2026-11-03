# Firmware host tests

From the project root, prepare the companion environment and install its requirements-test.txt as described in ../../../PC/v0.7/docs/setup.md, then:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.7/.venv/bin/python -m unittest discover -s Pico/v2.7/tests
```

Tests use dummy storage and mocked hardware, not live SD/USB data. All prior tests are retained; test_v27.py adds default-reject retry guidance, turn/short-click approval and hold rejection. Companion tests are in ../../../PC/v0.7/tests. Hardware acceptance is separate; see ../README.md.
