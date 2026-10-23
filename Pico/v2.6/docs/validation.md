# v2.6 / v0.6 validation — 23 October 2026

The owner confirmed that firmware v2.5.1 and companion v0.5 work on the actual Pico. That is the hardware baseline; it does not substitute for v2.6/v0.6 acceptance.

Automated checks for this release:

- 161 firmware tests passed: all 148 baseline cases plus 13 reliability/display/input tests. Includes the existing one-argument-next CircuitPython regression.
- 108 companion tests passed, including existing GTK interaction tests and eight new reliability cases covering permissions, full PC storage, marker failures before/after submission, timeout uncertainty, sanitized generation errors, result wording and stale ports.
- Firefox background JavaScript checks passed. The add-on/native host code is byte-identical to v0.5; its eight previously passing Firefox DOM tests were not rerun because browser behavior did not change.
- Shell syntax, both update.sh --help paths and the companion launcher --help passed. New Python sources parse and contain no added comments.

The initial tests caught an overlong LCD hint; it was shortened. Test fixtures were corrected to reuse the pairing helper methods. Existing marker-failure coverage now expects the handled local-file error event instead of an unnecessary connection-ending exception, while retaining its no-transmission and no-secret-disclosure checks. Timeout messages explicitly retain unknown-outcome wording.

No live SD data, Pico firmware or browser registration was modified. New versions were copied via commands from v2.5.1/v0.5; only required source files were edited. See copied-files.json for byte comparisons.

Remaining owner checks: encoder acceleration feel, LCD screens and PIN/approval behavior, local/app dummy typing, cancellation/reconnect and error presentation. See ../README.md. No backup/restore feature, data migration, OLED driver or Pico 2 security configuration is included.
