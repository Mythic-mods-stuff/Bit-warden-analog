# v2.8 / v0.8 validation — 10 November 2026

Host tests use temporary storage and dummy credentials. No live vault contents were read and no firmware was installed.

- Firmware: **186 tests passed**, 37.213 seconds.
- Companion: **126 tests passed**, 68.801 seconds, including GTK interface tests. Existing GTK/PyGObject deprecation warnings were nonfatal.
- After adding a custom-sequence preview hint, all **51 GTK interface tests passed again**, 1.893 seconds.
- Static checks: 67 Python files parsed; no added/changed Python code comments; shared entry validation matches byte-for-byte; updater/launcher shell syntax and --help passed; firmware updater is byte-identical to v2.7.2 and scripts retain executable permissions. No connected-device dry-run/install was performed.
- Added coverage: encrypted metadata round-trip and old-entry compatibility, strict sequence validation and complete preflight, exact HID order without implicit Enter, cursor insertion/deletion and masking, stable folder/favourite targets, physically approved metadata writes and failed-write locking, authenticated lock and queued-action cancellation, catalogue privacy, capability negotiation and GTK controls.

Reproduce from the project root after installing companion requirements-test.txt in its launcher-created environment:

```sh
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.8/.venv/bin/python -m unittest discover -s Pico/v2.8/tests
PYTHONDONTWRITEBYTECODE=1 ./PC/v0.8/.venv/bin/python -m unittest discover -s PC/v0.8/tests
```

## Physical acceptance still required

Use dummy entries and an empty text editor. Verify maintenance dry-run/install, cold boot and old-entry unlock. Test insertion and backspace at the beginning/middle/end, masked password cursor, PIN entry and hold cancellation. Toggle favourites, move entries between folders, restart and check persistence and filtered target selection. Approve and reject companion metadata changes.

Save Username → Tab → Password with no Enter, test both local and companion custom actions, and verify the destination sees exactly those steps. Test explicit Enter separately. Check US/DE layouts and unsupported characters. With Firefox focus On, custom output must be refused; existing assisted combined output must still work. Test Instant typing both On and Off.

Lock from the paired companion during idle, approval, countdown and active dummy typing: remaining output must stop, the app must clear its catalogue/drafts, and unlocking must require the Pico PIN. Verify auto-lock, reconnect and uncertain-outcome notices. Already completed output/save cannot be reversed. No live-device acceptance or performance timing is established by host tests.

Historical source-comparison reports remain in the original release snapshot. The current download omits duplicate historical reports and baseline copies.

## GitHub-layout recheck

Before publication, the same suites passed in the organized checkout: 186 firmware tests in 11.784 seconds and 126 companion tests in 51.102 seconds, including GTK tests and with no skips reported. These historical results are retained here; duplicate publication reports have been removed from main. Only publication paths in documentation, the companion updater wrapper and fixture imports were adapted. Live-device acceptance remains outstanding.

## Download cleanup

The source-r2 tag refreshes packaging and documentation only. Firmware, companion and Firefox implementation files are unchanged. Main contains only current release directories, essential documentation, bundled libraries, tests and release tooling. Older versions remain available through immutable release tags and GitHub source archives, without archive branches. No firmware was installed.

The cleaned current-only source tree passed 186 firmware tests in 31.066 seconds and 126 companion tests in 64.429 seconds, including GTK. Seven release-tool tests passed, including a check that publication pushes only main and release tags. All current documentation links resolve and implementation bytes match the original v2.8/v0.8 snapshot. No live firmware installation was performed.
