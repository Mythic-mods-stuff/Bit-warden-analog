# Pico Vault v2.8

Built from v2.7.2 for the existing Pico, encoder, 20×4 I²C LCD and SPI SD card. Use companion v0.8 for the new desktop controls. Previous releases remain intact. This release has no buzzer or multiple-vault feature.

## Features

- **Custom typing sequence:** select an entry → Type custom sequence. In the companion edit its saved steps, for example Username → Tab → Password. Only listed steps run; add Enter explicitly if wanted. Legacy typing actions still finish with Enter. Sequences contain 1–12 steps from Username, Password, Tab and Enter, including at least one credential field. Empty referenced fields, unsupported layout characters and output over 4,096 HID reports fail before typing. Custom sequences require Settings → Firefox focus Off; existing Firefox-assisted combined typing is unchanged.
- **Folders and favourites:** Credentials → Folders / favourites filters the list. In an entry, toggle Favourite or edit Folder; favourites sort first. One folder per entry, at most 20 printable ASCII characters, with no leading/trailing spaces. Empty means Unfiled. The companion can edit metadata and filter by folder, favourite and search without downloading passwords. Remote changes still require approval on the Pico.
- **Cursor editing:** while editing non-PIN text, select Cursor. Turn to move, click or hold to finish positioning, then select a character to insert there. Delete removes the character before the cursor. A hold outside cursor mode cancels the editor. Password previews stay masked; PIN entry remains unchanged.
- **Lock from companion:** a paired app can send Lock Pico now, even during a pending action. The device clears its unlocked session and cancels remaining work. Already typed characters or completed saves cannot be undone. Unlocking still requires the PIN on the Pico.

Instant typing remains On by default for local actions; saved Off is preserved. Companion typing retains physical approval and its focus delay. Select Saved custom sequence in the companion to use saved steps; merely saving steps does not change the legacy typing modes.

## Update

Close the companion. Hold the encoder button while plugging in USB, then release it to enter maintenance. From this release directory:

```sh
./update.sh --dry-run
./update.sh
```

Use `--target /your/CIRCUITPY` on both commands for a different mount point. The updater verifies the maintenance target, skips identical files and verifies installed bytes. It preserves SD contents, PIN, pairing, preferences and device settings.toml. Eject visible drives, unplug, reconnect normally, then run `../../PC/v0.8/run.sh`. The companion's update.sh forwards to this updater. Nothing is flashed automatically by preparing or starting this release.

## Storage and rollback

Existing entries open without conversion. Folder, favourite and sequence fields are encrypted inside the existing authenticated SD payload when saved. Keys, PIN handling and encryption construction are unchanged. The limits remain 24 entries and 8,192 payload bytes, including metadata. Metadata takes space from that shared budget.

**Older firmware cannot read snapshots containing the new fields.** Do not downgrade after saving metadata without a tested compatible backup and a deliberate plan for any newer edits. See [rollback](docs/rollback.md). The update itself does not rewrite vault snapshots. Pairing and hardware preferences remain separate from entry metadata.

See [setup](../../PC/v0.8/docs/setup.md), [validation and hardware checks](docs/validation.md), [current build](docs/current-build.md), and [copy comparison](docs/changes-from-v2.7.2.json). Older comparison files retained in this copy describe their historical releases.
