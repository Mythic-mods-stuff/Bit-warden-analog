# Firmware host tests

From the development workspace, run the v3.0.4 suite with a Python environment that has the required test dependencies:

```sh
python -m unittest discover -s v3.0.4/tests
```

Tests use dummy data and temporary files. The inherited suite includes legacy LCD-driver contract tests; those test inherited code and do not make a character LCD part of the v3.0.4 hardware target. OLED integration and physical UI behavior still require hardware acceptance. See [validation](../docs/validation.md).
