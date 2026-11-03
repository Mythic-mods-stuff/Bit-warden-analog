# Pico Vault v2.7

Pairing guidance release copied from v2.6. Earlier releases are preserved. Companion v0.7 adds clearer serial-permission, new-PC and physical-approval instructions. No firmware is deployed automatically.

## Changes

When a pairing request is physically rejected, the LCD now says `Pairing rejected`, `Turn to Approve`, `Short click; retry`. Clicking the notice returns to Companion PC settings so the owner can reopen pairing. Reject remains the initial selection, and holding always rejects. Other approval screens retain their existing behavior. Device information identifies v2.7 and companion v0.7.

Encryption, SD layout, PIN rules, USB protocol, input timing, physical approval, reset, Firefox behavior and pairing persistence are unchanged. No OLED or Pico 2 driver, backup/restore or data migration is included. Companion v0.7 also works with capability-compatible v2.5/v2.6 firmware; v2.7 supplies the LCD guidance.

## Update

Close all companion instances. Hold the encoder button while connecting the Pico, then release it to enter maintenance. From this directory:

```sh
./update.sh --dry-run
./update.sh
```

Use `--target /your/CIRCUITPY` if the mount differs from `/run/media/user/CIRCUITPY`. Only changed/new firmware is copied and verified. SD contents, PIN, pairing, preferences and device settings.toml are preserved. Never format the card for an ordinary update. Eject visible drives, unplug, and reconnect normally. Start the app with `../../PC/v0.7/run.sh`. No re-pairing is required when the existing PC pairing record is intact.

See [setup and troubleshooting](../../PC/v0.7/docs/setup.md), [current build](docs/current-build.md), [validation](docs/validation.md), and [copy comparison](docs/changes-from-v2.6.json). Inherited documents describe previous releases unless explicitly updated.

## Hardware acceptance

Use dummy data. Confirm existing PIN, entries, settings and pairing survive the update. Reject one pairing attempt and check all LCD rows fit, continue back to Companion PC settings, reopen Pair computer, compare codes, turn to Approve and short-click. Verify holding rejects even after selecting Approve. If pairing already exists, testing replacement requires deliberately forgetting it first; this is not needed for the upgrade itself. Confirm normal browsing, local/app typing, save/delete approvals and reconnect behavior remain intact. Host tests do not substitute for these physical checks.
