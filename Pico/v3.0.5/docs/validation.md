# v3.0.5 validation status

The owner reports v3.0.5 works perfectly on the Pico 2 WH running CircuitPython 10.3.2. The SD block device initialized successfully (`card.count()` returned 123596800), but mounting failed because `/sd` was missing. v3.0.5 creates that directory during boot and packages `sd/.keep` so file-copy installation also creates it. The standalone OLED tester and integrated display are confirmed working. The owner previously confirmed the integrated OLED screen fixes; the batched refresh was introduced in v3.0.4.

Automated tests were not run for this patch. The inherited host suite contains legacy character-LCD driver tests; those tests do not validate the SH1106 driver or OLED layouts.

## Further checks

Verify maintenance-mode SD access and updater dry-run as needed. Preserve PIN, SD contents, pairing, preferences and device settings. Do not test destructive or recovery flows against the only copy of a real vault.
