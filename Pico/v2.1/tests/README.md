# v2.1 test notes

Run all tests in this directory, including `test_companion.py`, `test_generator.py`, `test_maintenance.py`, and `test_update.py`. The inherited v2 scenarios below remain applicable; new SD-export checks and the upgrade procedure are in `../docs/v2.1.md`. All device tests remain pending.

# Verification checklist

The v2 review build has host tests in `test_vault.py`; all hardware tests remain pending. Run `PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s Pico/v2.1/tests -v` from the project root. The host tests require the `cryptography` package, use temporary directories, and adapt `aesio` to a host AES implementation; this does not prove CircuitPython AES behavior. Do not import `firmware/code.py` in host tests: its top-level code initializes peripherals and can write vault files.

## Completed inspection checks

- Archived and live Pico firmware/library inventories match: 30 files, including 26 library files.
- Initial development copy and frozen baseline match the archived originals.
- Source parses under host Python; this is not proof of CircuitPython compatibility.
- Three dummy HMAC and three dummy PBKDF2 inputs match host standard-library results.
- No SD data was copied or read; no serial command or recovery helper was run.

## Baseline hardware reproduction: owner run after prerequisites

Before running: confirm LCD/SD logic voltage compatibility, resolve SD-format/read-only observations, identify an approved dummy-data card, and preserve any test state worth keeping outside Git. Power down before moving the SD card. Do not let host and Pico independently write the same filesystem simultaneously. Do not run the destructive test scripts in `code_old_ver/` against existing data.

Using the currently installed v1.1, without deploying the v2 copy:

1. Record boot behavior, SD detection, and whether the existing correct dummy PIN unlocks. If setup unexpectedly appears for an existing vault, stop rather than creating a PIN over it.
2. Record encoder direction and detents per menu step. Check short press and long press at slow and fast rotation speeds.
3. In an approved write test, add a uniquely named dummy entry, restart safely, and verify it survives. Use no real passwords.
4. Test manual lock and default two-minute auto-lock, including while inside submenus. Record settings changes and restore the chosen baseline timeout afterward.
5. For HID only, focus a harmless local scratch text field. Remember v1.1 types immediately on selection and sends Enter. Check a dummy username and password with punctuation under the host's actual keyboard layout. Do not use a terminal, chat, browser login, or any app where Enter triggers a consequential action.
6. Check USB unplug/replug behavior. Do not cut power during writes in baseline reproduction.

Record pass/fail, observed behavior, firmware identity, card identity/format, and host keyboard layout. Do not record a PIN or credential values in committed notes. Failed-PIN lockout/recovery tests are separate because they modify metadata.

## Later milestone tests

Use dummy fixtures created specifically for the approved change. Host tests should cover state transitions and storage failures without executing hardware entry points. Add meaningful tests alongside behavior changes, not copies of implementation details.

- Input/UI: detent normalization, no duplicate click after hold, Back/Cancel, timeout in every state, no HID from stale confirmation.
- Authentication/HID: no unsolicited output, approved-field-only output, layout preflight, key release after errors, sanitized logs, no unauthenticated lockout reset.
- Storage: missing metadata with surviving data, malformed schemas, unsupported versions, authentication failure, out-of-space/write failures, and interrupted transaction recovery. Preserve the last committed generation; do not silently mask tampering via rollback.
- Factory reset: normal completion, cancellation, auto-lock before approval, failed deletions, incomplete/corrupt reset records, and power interruption before/after each transaction step. Reboot must never report false completion or reopen old data during a pending reset. Verify new PIN setup, defaults, and removal of ALL SD files, including an unrelated sentinel. Pico firmware must survive. This supersedes the original limited-deletion proposal.
- Final hardware pass: approved test card only, controlled power cuts only after the transaction design is reviewed. File deletion does not prove physical or cryptographic erasure.
