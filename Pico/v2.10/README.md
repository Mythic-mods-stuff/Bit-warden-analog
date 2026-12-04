# Pico Vault v2.10

Prepared from v2.9 for the existing RP2040 Pico, 20×4 I²C LCD, encoder and SPI SD module. This release redesigns the LCD navigation and editor screens while preserving the existing vault, companion and input flows. Use companion v0.9. No OLED/Pico 2 driver or new wiring is included. This release is prepared locally; it has not been installed or published automatically.

## New features

- **Simplified LCD interface:** menus show as many choices as fit on the 20×4 display, with the current choice marked and a position counter omitted. Credentials, Add credential, and Categories are together in the credential menu. Generic section headings are hidden. The open/back hint appears on the locked start screen. Settings and credential actions are grouped into smaller menus. PINs and passwords stay masked, and destructive actions still require a separate confirmation.
- **Encrypted backup/restore:** in companion Settings choose Back up encrypted vault or Restore encrypted backup. Every export requires approval on the unlocked Pico. Restore replaces all entries and encrypted vault settings, requires physical approval and the backup PIN entered on the Pico, and finishes locked. The PC receives only the encrypted snapshot; it never receives a PIN, plaintext passwords or vault keys. Pairing and flash hardware preferences are not in backups.
- **Wait and Shift+Tab steps:** edit the saved sequence in the companion. Example: `username, enter, wait:2, password, enter`. Wait steps are 1–30 whole seconds, at most 60 seconds total; there are at most 12 steps including a credential field. Shift+Tab is `shift_tab`. Only listed steps run. All characters are preflighted; no implicit Enter is added. Custom sequences still require Firefox focus Off. Waits do not block button/USB/auto-lock handling.
- **Change PIN:** on the unlocked Pico choose Settings → Change PIN. Enter the current PIN, a new 6–10 digit PIN and its confirmation. A fresh salt/keys and verified replacement snapshots are created; the Pico then locks. Entries/settings remain. Old backups keep their old PIN. Pairing is unchanged.
- **Per-entry typing profiles:** the companion entry editor offers Default/US/German ISO layout and an optional 0–30 second starting-delay override. Default layout inherits the vault layout. No delay override means the companion's global focus delay for remote typing, and the existing immediate local action for standalone typing. Overrides affect local and companion output; the Pico review shows the effective remote delay/layout. Firefox-assisted combined typing uses the entry layout too.
- **Guided firmware updates:** companion Settings → Choose firmware ZIP and check update. The app disconnects, asks for maintenance mode/mount point, validates the ZIP and runs the trusted bundled updater in dry-run mode. Install is enabled only after success; changing the mount invalidates that check. Installing checks the device again. Eject drives and reconnect normally afterwards. Only official supported firmware ZIPs should be selected; prototypes without firmware/boot.py are not supported by the wizard.
- **Safe reconnect:** enabled in the companion Connection panel after a successful connection. It looks only for the same nonempty USB serial, requires a unique match, attempts at most five reconnects and creates a new protocol session. No commands, approvals or typing are replayed. Manual Disconnect disables reconnection until connecting again. Uncertain outcomes remain marked for checking.

## Update the Pico

Close the companion. Hold the encoder button while connecting USB, then release it for maintenance. From this release folder:

```sh
./update.sh --dry-run
./update.sh
```

The updater defaults to `/run/media/<current-username>/CIRCUITPY`; pass `--target /your/CIRCUITPY` for a different mount. It verifies the maintenance target, copies changed/new files and verifies installed bytes. SD data, PIN, pairing, flash preferences and device settings.toml are preserved. Eject visible drives and reconnect normally. Start `../companion-app-v0.9/run.sh`. The companion wrapper currently targets v2.9; update through this release's `update.sh` until a matching companion package is prepared.

## Backups, replacement and recovery

Save backup files outside the source checkout and retain a known-good off-card copy. A backup is an authenticated encrypted snapshot, not a plaintext password export. Its original PIN is needed even after changing the live vault PIN. Short PINs still allow offline guessing of copied backups. The companion checks format/size; only the Pico authenticates/decrypts it. A corrupt backup or wrong PIN is rejected before replacing vault snapshots. Backup writes on the PC use private temporary files, verification and atomic replacement.

For a replacement card on an already paired Pico, connect normally and use Restore while locked. On a new/unpaired Pico, create an empty vault and pair that computer first, then restore with the backup's PIN. Restore preserves that Pico's pairing/hardware preferences and does not format the SD card. It restores the backup's auto-lock/layout settings, which may differ from the current vault.

PIN changes/restores stage and verify a new encrypted snapshot, persist replacement intent, write/verify both active snapshots, then clear intent. If interrupted, normal unlock requires explicit saved-copy recovery. Enter the new/backup PIN to finish from the staged snapshot. The old PIN can roll back only while an authentic old snapshot still remains. Once both slots have been replaced, use the new PIN. Never delete pending/staged files manually or downgrade during an unfinished replacement. Fault-injection tests cover the software boundaries; actual FAT/SD power-loss behavior still needs hardware acceptance.

Restore/save/typing requests are never automatically retried. A lost reply can leave an uncertain outcome: inspect the Pico and destination before acknowledging or retrying. Lock/cancel cannot undo completed writes or already emitted characters. Long waits remain subject to auto-lock; remote traffic does not extend its timer.

## Compatibility

Encryption remains AES-256-CTR plus HMAC-SHA256 with the existing snapshot schema and PBKDF2 parameters. Payload limits remain 24 entries and 8,192 plaintext bytes including metadata. Backups use the existing version-2 snapshot header; this restore flow accepts the current 4,000-iteration format. Version-1 files still use the existing explicit legacy import, not this backup API.

Old entries open without rewriting. v2.8 cannot read entries containing the new profile fields or dictionary wait steps. Older companions do not recognize the v2.9 capability set; use v0.9. Companion v0.9 retains basic operation with supported older firmware but disables new features there. See [LCD navigation](docs/ui-navigation.md), [rollback](docs/rollback.md), [validation](docs/validation.md), [current build](docs/current-build.md), and [companion setup](../companion-app-v0.9/docs/setup.md).
