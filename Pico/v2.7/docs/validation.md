# v2.7 / companion v0.7 validation — 3 November 2026

## Automated results

- Firmware: 164 tests passed in 33.049 seconds, including all 161 inherited tests and three new pairing guidance/approval tests.
- Companion: final complete suite passed 115 tests in 64.330 seconds, including GTK tests with an available display, five new setup/error tests and two new GTK pairing guidance checks. No skipped tests were reported.
- A separate UI-only run passed 47 tests. The first complete companion run caught the removal of the clear phrase `not paired` expected by an existing revocation test; the message was corrected, preserving the test and adding new-PC guidance, before the final complete passing run.
- bash -n passed for the firmware updater, companion updater, launcher and setup checker. Both updater --help paths and the companion launcher --help passed.
- The launcher created a fresh local .venv and installed pyserial 3.5. Host tests additionally used cryptography 50.0.2 via requirements-test.txt; GTK/PyGObject came from OS packages. The local environment is excluded from release copy comparisons/source control.
- The read-only setup checker ran successfully and reported active/configured uucp membership and current serial read/write access. It did not open a port, submit a command or read credential/pairing contents.
- Changed/new Python sources parse and add no Python comments. Existing comments in copied files are preserved.
- The firmware updater is byte-identical to v2.6 and the companion wrapper forwards to v2.7. Inherited updater tests exercised changed-only copying, dry-run and preservation with temporary fixtures; no live firmware dry-run or deployment was performed.
- All 30 inherited baseline files and all eight Firefox helper files are byte-identical to their previous releases. Browser DOM tests were not rerun because the helper implementation is unchanged.

GTK/PyGObject produced deprecation warnings from inherited style-context calls and the installed event-loop integration. They did not fail tests; those unrelated implementations were preserved.

## Release copy verification

Releases were created with filesystem copy operations from v2.6/v0.6, excluding .venv, caches and compiled Python cache files. Only required files were edited afterward. SHA-256 comparisons in copied-files.json and changes-from-v2.6.json describe the firmware release; ../../../PC/v0.7/changes-from-v0.6.json describes the companion. Generated comparison manifests exclude themselves. Inherited version-specific comparison files are historical records.

Only firmware/vault_app/app.py and firmware/vault_app/settings.py change in deployed firmware. The former adds the pairing-specific rejection notice/return destination and updates the displayed companion version; the latter bumps VERSION. Cipher/storage, boot.py, input/HID, bundled .mpy dependencies and all other deployed Python files are byte-identical to v2.6.

## Hardware acceptance still required

The owner previously confirmed v2.6/v0.6 running. This release has not been installed on the Pico. Close the companion, enter maintenance and use update.sh --dry-run before update.sh. Confirm preserved dummy entries/PIN/settings/pairing, LCD text fitting, default rejection, Approve plus short click, hold rejection, menu return, app/local typing, write/delete approval and reconnect behavior. See ../README.md and ../../../PC/v0.7/docs/setup.md.

No live SD/vault data, system permissions, browser registrations or Pico firmware were changed while building this release. No automatic pairing/action retries, protocol migration, encryption changes, backup/restore or new hardware drivers were added.
