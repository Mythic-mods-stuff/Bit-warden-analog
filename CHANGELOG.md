## Companion v0.12 — Linux dependency setup and simpler UI

- Copied from v0.11. Adds `install-deps.sh` for apt, dnf/yum, pacman, zypper, apk, xbps and emerge; prepares Python/GTK/PyGObject, pyserial and the companion environment, then runs the existing Pico-specific serial permission helper.
- Removes folder/favourite UI and the bundled Firefox extension/native helper. Legacy folder/favourite metadata is ignored by the interface; focus-assisted typing is cancelled before output.
- Companion updater targets the v3.0.4 firmware release. No automated tests were run and no hardware was updated.
- The v0.12 source refresh removes a stray over-indented `return` that caused an `IndentationError` at startup. The owner confirmed the corrected companion starts successfully; no new companion version was created.

## Companion v0.11 — GTK binding preflight

- Copied from v0.10. Detects an incomplete `gi` namespace before loading the interface and checks GTK 4 during setup.
- No automated tests were run.

## Companion v0.10 — Automatic Pico serial access setup

- Copied from v0.9. Adds automatic device-specific Pico serial access setup using Polkit.
- No automated tests were run.

# Changelog

## Firmware v3.0.5 / Companion v0.12 — Pico 2 WH SD mount fix

- Creates the `/sd` mount-point directory when missing and includes it in fresh file-copy installs, fixing the Pico 2 WH “Mount point directory missing” failure after successful SD initialization.
- The owner confirmed v3.0.5 works perfectly on Pico 2 WH running CircuitPython 10.3.2. Companion v0.12 remains unchanged except its updater now targets firmware v3.0.5.
- Automated tests were not run for this firmware patch. Publishing does not install firmware.

## Firmware v3.0.4 / Companion v0.9 — Batched OLED refresh

- Batches all OLED label updates and requests one refresh per screen update.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v3.0.3 / Companion v0.9 — OLED stale-pixel redraw fix

- Keeps OLED labels at fixed width so shortening text clears right-edge residual pixels.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v3.0.2 / Companion v0.9 — OLED row, alignment and typing fixes

- Limits rendering to seven full rows, aligns menu labels and fixes local typing actions.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v3.0.1 / Companion v0.9 — OLED alignment adjustment

- Moves OLED text one pixel right to correct the reported slight left shift.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v3.0 / Companion v0.9 — OLED UI redesign

- Introduces the 128×64 SH1106 OLED UI for Pico WH and simplifies navigation.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v2.10 / Companion v0.9 — LCD menu simplification

- Simplifies the 20×4 LCD menus while preserving vault and companion flows.
- Source and hardware validation status are documented in the version README and validation guide. Repository publication does not install firmware.

## Firmware v2.9 / Companion v0.9 — 2026-11-13

- Encrypted backup export with physical approval, and authenticated restore with replacement approval and the backup PIN on the Pico. PC files remain encrypted; restore preserves hardware preferences/pairing and finishes locked.
- Change PIN in Pico Settings, verifying the current/new/confirmation values and staging verified replacement snapshots. Interrupted replacement requires explicit recovery; old backups keep their old PIN.
- Wait steps and Shift+Tab in saved sequences, with bounded duration and cancellation/auto-lock support.
- Per-entry US/DE/inherited layout and optional starting-delay override, editable through the companion with physical review.
- Guided firmware ZIP selection, maintenance-target dry run and explicit install using a trusted bundled updater.
- Bounded same-serial automatic reconnection without replaying actions; manual disconnect disarms it and uncertain outcomes stay marked.
- Validation: 197 firmware tests and 147 companion tests passed, including GTK and fault injection. Source/library copies remain byte-identical where unchanged. Hardware acceptance is still required. Publishing this release does not install firmware.

See [firmware usage/recovery](Pico/v2.9/README.md), [companion usage](PC/v0.9/README.md) and [validation](Pico/v2.9/docs/validation.md). New profile/wait metadata is not readable by older firmware; complete any replacement recovery before considering rollback.

## Firmware v2.8 / Companion v0.8 — 2026-11-10

### Added

- Per-entry custom typing sequences using Username, Password, Tab and Enter. Example: Username → Tab → Password, without submitting the form. Build/edit steps in the companion and select Saved custom sequence, or choose Type custom sequence on the Pico.
- One folder per entry, favourites, favourite-first sorting, and companion folder/favourite/search filters. Metadata edits require physical approval on the Pico.
- Cursor positioning in non-PIN Pico editors, insertion at the cursor and backspace before it. Password previews stay masked.
- Lock Pico now from the paired companion, including while an action is pending. Unlocking still requires entering the PIN on the Pico.

### Compatibility and upgrading

- Built from firmware v2.7.2 and companion v0.7. Prior release folders are preserved; unchanged files are copied byte-for-byte.
- Install using Pico/v2.8/update.sh in maintenance mode, starting with --dry-run. The companion update.sh forwards to it. PIN, pairing, preferences, device settings.toml and SD files are preserved. See [firmware instructions](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.8-v0.8-source-r2/Pico/v2.8/README.md) and [companion instructions](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.8-v0.8-source-r2/PC/v0.8/README.md).
- Existing entries open without conversion. New metadata is encrypted inside the existing authenticated vault payload; the PIN/key scheme is unchanged. Limits remain 24 entries and 8,192 payload bytes including metadata.
- **Earlier firmware cannot read snapshots after extended metadata is saved.** Read the [rollback limits](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.8-v0.8-source-r2/Pico/v2.8/docs/rollback.md) before downgrading.
- Custom sequences require Firefox focus Off and add no implicit Enter. Legacy typing and Firefox-assisted combined typing retain their existing behavior. Companion writes and typing retain physical approval and the focus delay.
- Lock cancels remaining work and clears the unlocked session. It cannot undo already emitted keystrokes or completed writes; uncertain outcomes must be checked before retrying.

### Validation

186 firmware and 126 companion tests passed, including GTK tests. All 51 interface tests passed again after adding the saved-sequence preview. SHA-256 copy manifests accompany both releases. Physical hardware acceptance is still required; see [validation](https://github.com/Mythic-mods-stuff/Bit-warden-analog/blob/release-v2.8-v0.8-source-r2/Pico/v2.8/docs/validation.md). Preparing and publishing this release does not flash a device.

## Earlier releases

- **Firmware v2.7.2:** Instant typing defaults On when no preference is saved; explicitly saved Off is preserved.
- **Firmware v2.7.1:** added the Instant typing setting to skip the local Send to focused app confirmation.
- **Firmware v2.7 / Companion v0.7:** improved pairing rejection guidance, new-PC setup and serial-permission diagnosis; added read-only setup checks and reproducible update instructions.

Older versions retain their documentation in their release source archives.

## Every preserved numbered release

These retrospective source releases were prepared from preserved version folders. Dates of original releases are not reconstructed. Firmware-only bundles precede the desktop companion; later patches reuse the documented compatible counterpart.

| Release | Changes |
|---|---|
| [v2.9-v0.9](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.9-v0.9) | Backup/restore, PIN changes, waits, profiles, guided updates and safe reconnect. |
| [v2.8-v0.8](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.8-v0.8-source-r2) | Custom typing sequences, folders, favourites, non-PIN cursor editing and authenticated companion locking. |
| [v2.7.2-v0.7](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.7.2-v0.7) | Instant typing defaults On when absent while preserving explicitly saved Off. |
| [v2.7.1-v0.7](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.7.1-v0.7) | Optional Instant typing setting skips the local send confirmation; initially Off by default. |
| [v2.7-v0.7](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.7-v0.7) | Pairing-rejection guidance, new-PC and serial-permission diagnosis, setup checker and reproducible setup instructions. |
| [v2.6-v0.6](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.6-v0.6) | Clearer storage/USB/local-record failures, faster random-length selection, field counts and a display-rendering seam for future OLED support. |
| [v2.5.1-v0.5](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.5.1-v0.5) | CircuitPython iterator compatibility fix for the shared typing driver. Companion remains v0.5. |
| [v2.5-v0.5](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.5-v0.5) | Up to 512-character fields, incremental keyboard output and optional Firefox-assisted combined typing. |
| [v2.4-v0.4.2](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.4-v0.4.2) | Click the selected credential again to deselect it and hide its action controls. |
| [v2.4-v0.4.1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.4-v0.4.1) | Companion interface refinements: connection sidebar, independent Edit picker and contextual actions. |
| [v2.4-v0.4](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.4-v0.4) | Companion credential selection, metadata catalogue, update/delete controls and delayed approved HID typing. |
| [v2.3-v0.3.1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.3-v0.3.1) | Companion fix for disconnects during slow Pico unlocking: retain and resume the outstanding status request. |
| [v2.3-v0.3](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.3-v0.3) | Companion updates to a Pico-selected credential, layout-aware generation, approval/progress and uncertain-save reminders. |
| [v2.2-v0.2](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.2-v0.2) | Authenticated pairing and physically approved saving of new credentials from the companion. |
| [v2.1-v0.1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.1-v0.1) | Read-only companion device discovery and locked/unlocked status over USB CDC. |
| [v2.02](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.02) | Random username/password generation in the Pico character editor. |
| [v2.01](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2.01) | Optional SD exposure in maintenance mode and clearer setting, typing and reset messages. |
| [v2](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v2) | Modular firmware, local PIN unlock, encrypted alternating verified SD snapshots, credential editing, USB typing and recovery workflow. |
| [v1.1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v1.1) | Revised prototype preserved as the known-working baseline for the v2 development workspace. Original validation and upgrade limitations apply. |
| [v1](https://github.com/Mythic-mods-stuff/Bit-warden-analog/releases/tag/release-v1) | Original archived CircuitPython password-vault prototype. |

## Repository and download cleanup

- Removed separate archive branches; frozen tags and GitHub Releases preserve every numbered version.
- Main keeps only v2.8/v0.8 and the files needed to run, understand, test or maintain them. Removed duplicate administrative reports, historical comparison files and copied prototype baselines.
- Releases use GitHub’s Source code ZIP/tar.gz instead of duplicate uploaded ZIP/checksum attachments.
- The latest source archive is refreshed under release-v2.8-v0.8-source-r2. The original tag remains preserved; firmware, companion and Firefox implementation files are unchanged.

## Easier downloads

Every numbered release now offers clearly named Firmware-vX.zip and Companion-vY.zip assets with direct download links and a short start guide. Versions before the companion existed have firmware only. Component downloads omit tests and historical administrative files; complete source archives remain available. Packaged companion update wrappers target the firmware in their selected bundle. Implementation files and immutable source tags are unchanged.

## README line counts

The README now reports physical line counts for every current project part, with application and whole-project totals. A deterministic generator reads the current version registry and tracked files, GitHub Actions refreshes the table on main, pull requests check it, and release tooling rejects stale counts. This documentation/tooling update does not change firmware or companion behavior.
