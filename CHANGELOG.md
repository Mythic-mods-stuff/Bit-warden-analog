# Changelog

## Firmware v2.8 / Companion v0.8 — 2026-11-10

### Added

- Per-entry custom typing sequences using Username, Password, Tab and Enter. Example: Username → Tab → Password, without submitting the form. Build/edit steps in the companion and select Saved custom sequence, or choose Type custom sequence on the Pico.
- One folder per entry, favourites, favourite-first sorting, and companion folder/favourite/search filters. Metadata edits require physical approval on the Pico.
- Cursor positioning in non-PIN Pico editors, insertion at the cursor and backspace before it. Password previews stay masked.
- Lock Pico now from the paired companion, including while an action is pending. Unlocking still requires entering the PIN on the Pico.

### Compatibility and upgrading

- Built from firmware v2.7.2 and companion v0.7. Prior release folders are preserved; unchanged files are copied byte-for-byte.
- Install using Pico/v2.8/update.sh in maintenance mode, starting with --dry-run. The companion update.sh forwards to it. PIN, pairing, preferences, device settings.toml and SD files are preserved. See [firmware instructions](Pico/v2.8/README.md) and [companion instructions](PC/v0.8/README.md).
- Existing entries open without conversion. New metadata is encrypted inside the existing authenticated vault payload; the PIN/key scheme is unchanged. Limits remain 24 entries and 8,192 payload bytes including metadata.
- **Earlier firmware cannot read snapshots after extended metadata is saved.** Read the [rollback limits](Pico/v2.8/docs/rollback.md) before downgrading.
- Custom sequences require Firefox focus Off and add no implicit Enter. Legacy typing and Firefox-assisted combined typing retain their existing behavior. Companion writes and typing retain physical approval and the focus delay.
- Lock cancels remaining work and clears the unlocked session. It cannot undo already emitted keystrokes or completed writes; uncertain outcomes must be checked before retrying.

### Validation

186 firmware and 126 companion tests passed, including GTK tests. All 51 interface tests passed again after adding the saved-sequence preview. SHA-256 copy manifests accompany both releases. Physical hardware acceptance is still required; see [validation](Pico/v2.8/docs/validation.md). Preparing and publishing this release does not flash a device.

## Earlier releases

- **Firmware v2.7.2:** Instant typing defaults On when no preference is saved; explicitly saved Off is preserved.
- **Firmware v2.7.1:** added the Instant typing setting to skip the local Send to focused app confirmation.
- **Firmware v2.7 / Companion v0.7:** improved pairing rejection guidance, new-PC setup and serial-permission diagnosis; added read-only setup checks and reproducible update instructions.

Older version directories retain their own release documentation.
