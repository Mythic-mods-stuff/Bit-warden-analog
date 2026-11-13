# v2.9 / v0.9 validation — 13 November 2026

Prepared locally without inspecting a real vault, opening real serial ports, flashing firmware or changing browser registration. Previous releases remain preserved by immutable release tags; publishing this update does not install firmware.

## Executed host checks

- **197 firmware tests passed in 44.502 seconds**: all 186 inherited tests plus 11 new tests for staged PIN changes, interrupted/partial writes at each replacement boundary, old/new PIN recovery, verified active snapshots, old-backup compatibility, wait timing/cancellation, Shift+Tab and per-entry profiles.
- **147 companion tests passed in 86.982 seconds**, including GTK: all 126 inherited tests, 14 new transfer/updater/file tests and seven new interface/reconnect tests. Tests exercise encrypted backup export, rejected export/restore, wrong backup PIN, invalid MAC, restore onto an empty card with retained pairing, confirmed completion vs late cancellation, lost replies and persistent uncertainty, profile metadata, unsafe ZIPs, trusted updater/dry-run separation, same-serial reconnection, private-draft clearing and explicit install gating.
- After the final memory-use adjustment, all 11 new firmware storage/timing tests passed again (16.715 seconds) and all 14 transfer/updater tests passed again (23.208 seconds). After tightening wait-token parsing, all seven new GTK interface tests passed again (0.967 seconds).
- Existing GTK/PyGObject deprecation warnings were nonfatal. No skips were reported in the final runs. A test-only second application registration collision was fixed by giving the new GTK fixture its own application ID.
- 69 Python files parsed and existing Python comments were preserved. Shared firmware/host entry validation is copied identically. Firmware update.sh and the companion's trusted firmware-update.sh are byte-identical to the preserved v2.8 updater.
- The v0.9 launcher created a new local environment with pinned pyserial 3.5 and passed --help. Both updater wrappers passed shell syntax and --help without touching a mounted device. Tests used the existing v0.8 environment with cryptography and system GTK/PyGObject.

Reproduce from the development root (or install requirements-test.txt in the new launcher's environment):

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.9/.venv/bin/python -m unittest discover -s Pico/v2.9/tests
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.9/.venv/bin/python -m unittest discover -s PC/v0.9/tests
```

Detailed SHA-256 source comparisons and ZIP checks are local build artifacts, excluded from release source clutter. Unchanged bundled libraries and browser implementation remain copied byte-for-byte. Component ZIPs preserve executable modes and adapt only packaging paths/update wrappers; implementations match the prepared source.

## Hardware acceptance still required

Use a spare card and dummy credentials. Verify normal/maintenance boot, update dry-run/install, cold unlock and existing data. Export a backup, change an entry, reject a restore, then approve restore and enter its PIN on the Pico: the old contents/settings must return and the Pico must lock. Check wrong PIN, tampered file, transfer cancellation/expiration, USB removal, same-device reconnect and uncertainty acknowledgement. Repeat backup/restore with a near-capacity 8,192-byte payload to measure actual Pico heap use and latency. Test a replacement blank card on an already paired Pico; on a new Pico, create an empty vault and pair before restoring.

Change PIN with wrong current PIN, mismatched confirmation and a valid new PIN. Restart and unlock with the new PIN. Confirm the earlier backup still requires the old PIN. Do not cut power on a real vault to test recovery; host fault injection covers software boundaries, not every physical FAT/SD failure mode.

Use an empty text editor/test form to check Username → Enter → Wait 2s → Password, explicit Enter and Shift+Tab, US/DE per-entry layouts, inherited and overridden starting delays, cancellation during a wait and a fresh subsequent action. Verify no implicit Enter and that unsupported characters fail before output. Custom typing with Firefox focus On must be refused; existing assisted combined typing must still work. Auto-lock remains active and can stop a long sequence.

For the guided updater, check invalid ZIP, wrong/unmounted target and maintenance-mode instructions. Install must stay disabled after a failed check or changed mount. A successful install requires a second explicit click and verified device check. Interrupting the UI/USB must not be reported as success. Eject/reconnect normally afterwards. Verify that reconnection never repeats any save, restore or HID action and that Manual Disconnect stops reconnect attempts.

## Production publication-layout check

Before publishing v2.9/v0.9, the organized Pico/PC checkout passed all 197 firmware tests in 68.012 seconds and all 147 companion tests in 105.128 seconds, including GTK with no reported skips. All 11 release-tool tests passed in 0.050 seconds. Implementation files/libraries match the tested development folders byte-for-byte. Only documentation, updater paths and two companion fixture imports were adapted for the published layout. Device deployment, real-card power-loss acceptance and near-capacity heap/latency measurements remain unperformed.
