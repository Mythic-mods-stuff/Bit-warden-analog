# Pico Vault v2.7.1

Copied from v2.7 with an optional local instant-typing setting. Earlier releases remain intact; only required files were edited. Companion v0.7 remains compatible. No firmware is installed automatically.

## Instant typing

Unlock the Pico and open Settings → Instant typing. It starts Off. Click the setting to toggle it, acknowledge the status notice, then return to Credentials and select an account.

- Off: Type username, Type password and Type both + Enter retain the existing Cancel / Send to focused app confirmation.
- On: selecting one of those actions starts typing immediately, without that extra confirmation or a countdown. Focus the destination field before selecting the action. Existing output still ends with Enter; combined standalone output uses username → Tab → password → Enter.

The preference survives restarts and lock/unlock. Missing, invalid or unreadable preference data defaults to Off. Factory reset switches it Off. The updater preserves the preference on subsequent updates. It is stored as a non-secret Pico-flash preference in `/vault-typing.json`, separate from the encrypted SD settings, so no vault migration is required. Do not commit runtime preference files.

Companion-requested typing still requires fresh physical approval and retains its delay. USB checks, character/layout validation, auto-lock and cancellation remain. When Firefox focus is On, combined typing must still use the companion/add-on; enabling instant typing does not bypass that workflow. Username-only/password-only local typing uses the existing HID path.

## Update

Close the companion. Hold the encoder button while connecting the Pico, then release it to enter maintenance. From this release directory:

```sh
./update.sh --dry-run
./update.sh
```

For a different mount point, pass `--target /your/CIRCUITPY` to both commands. The updater copies/verifies changed and new firmware, skipping identical files. PIN, SD contents, pairing, preferences and device settings.toml are preserved. No reset, SD format, re-pairing or CircuitPython reinstall is needed. Eject visible drives, unplug, reconnect normally, then start `../../PC/v0.7/run.sh`.

Use this release's updater directly. The preserved companion v0.7 update.sh still targets v2.7, so it must not be used to install v2.7.1. Rolling back to v2.7 ignores the new preference; returning to v2.7.1 restores its saved value unless the preference was reset.

See [current build](docs/current-build.md), [validation](docs/validation.md), and [copy comparison](docs/changes-from-v2.7.json). Inherited release documents and comparison manifests describe historical versions. General PC setup is in ../../PC/v0.7/docs/setup.md; use the v2.7.1 updater paths for this release.

## Hardware acceptance

Use dummy credentials. After updating, verify Instant typing is Off and all three local typing actions still show the confirmation. Enable it, focus a plain text field, and check username, password and combined output without the extra prompt. Confirm Enter/Tab behavior, toggle Off again, and verify the prompt returns. Check the preference survives a normal restart. Check companion typing still asks for approval and Firefox-assisted combined typing still works through the app. Existing entries, PIN and pairing should remain intact. Do not reset a real vault just to test the reset default; that is covered by host tests.
