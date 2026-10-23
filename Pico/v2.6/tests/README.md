# Firmware host tests

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s Pico/v2.6/tests
```

Requires host cryptography for the aesio adapter. Tests use temporary dummy storage and mocked hardware, never the actual SD card or HID. Retains all v2.5.1 tests, including the restricted-next regression. Adds fast/slow/reversed random-length selection, cancellation and bounds, unchanged PIN/menu input, masked previews and counts, failure classification/session clearing, protocol sanitization and renderer caching/content separation.

Companion tests live in ../../../PC/v0.6/tests. Owner hardware confirmation of v2.5.1/v0.5 is the baseline, not confirmation of the new release. Follow ../README.md for new hardware checks.
