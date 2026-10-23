# Pico Vault v2.6

Reliability release copied from v2.5.1. The owner confirmed v2.5.1 and companion v0.5 work on real hardware; that is the baseline for this update. Earlier releases remain intact. No firmware has been deployed automatically.

## Included

- Errors distinguish USB typing, storage writes, full/read-only storage, low memory, settings persistence and internal failures. Exception strings, PINs and credential values are never added to diagnostics. Failed actions still lock and discard the active vault session.
- Random-length selection accelerates to steps of eight during fast turns in one direction. Slow down or reverse for single-character steps. The first movement is always precise. Limits remain 512 and the minimum required to include each selected group. Hold cancels generation without replacing the current draft.
- Field editors show character count/limit. Secret previews allocate only the visible mask; PIN entry remains masked and keeps its existing behavior.
- App.frame() produces screen content separately from render(). A hardware-free text_rows() renderer handles clipping, padding and the existing LCD character fallback. LCD writes remain cached. This provides a tested seam for an OLED renderer; the actual OLED driver and graphical layout remain future work.
- Companion v0.6 gives more specific connection/local-record errors and distinguishes typing, deletion, saving and pairing results. It retains conservative outcome markers and never automatically retries an uncertain action.

Backup/restore is deliberately deferred. SD encryption, file format, full-card reset, USB protocol version, PIN rules and Firefox field selection remain unchanged. No new parts are required. Long-field editing remains append/delete at the end; this release does not introduce a cursor editor.

## Upgrade

Close the companion. Hold the encoder button while connecting the Pico, then release it to enter maintenance:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.6"
./update.sh --dry-run
./update.sh
```

The executable updater copies/verifies only changed/new firmware and skips identical files. PIN, vault files, SD contents, pairing and preferences are preserved. No reset, SD format or CircuitPython reinstall is needed. Do not manually replace the device settings.toml.

Eject visible drives, unplug and reconnect normally. Start the companion:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.6/run.sh"
```

No re-pairing is required. Existing Firefox helpers from v0.5 remain compatible; do not rerun their installer just for this release. Firefox focus Off keeps username → Tab → password → Enter; On retains the companion/add-on requirement.

## Test on the Pico

1. Unlock and verify existing dummy entries and settings remain. Repeat username, password and combined output locally and through the companion; test Firefox focus On/Off as appropriate.
2. In an editor select Random. Turn slowly, then rapidly in one direction; verify fine steps versus eight-step acceleration. Reverse or pause to regain precision. Check both limits. Hold to cancel and verify the previous field is retained.
3. Verify the character count and masked password preview. PINs, menu navigation, physical approval and reset confirmation must behave as before.
4. Unplug during a dummy typing action: inspect for partial text and ensure there is no automatic retry. Use the companion's status/sidebar to reconnect. Test opening a stale port or one occupied by another serial app; errors should describe that context rather than suggest SD failure or unnecessary pairing.
5. Check ordinary LCD screens, scrolling menus, pairing and approval pages. New host tests inject failures without manipulating the real SD card. Do not intentionally corrupt storage to trigger an error.

See docs/validation.md for automated checks and docs/copied-files.json for the release comparison. Real hardware confirmation is still required for this version. RP2040 extractable flash, short-PIN offline attacks, focus races and lack of forensic SD erasure remain existing limitations.

Rollback to v2.5.1 does not require data migration. Releases before v2.5 reject fields longer than 64 characters; do not roll back to those with long entries present.
