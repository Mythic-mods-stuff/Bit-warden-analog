# Pico Vault Companion v0.4

Native GTK 4 desktop app for the existing Pico vault. Built by copying v0.3.1, preserving the previous release. Use with firmware v2.4. New: select credentials in the app, update or delete them, and request delayed HID typing. The interface has separate Credentials, Add/Edit and Settings pages, with the generator collapsed until needed.

## Upgrade and launch

Close the old app. Connect the Pico in maintenance mode by holding the encoder button at USB connection, then release it:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.4"
./update.sh --dry-run
./update.sh
```

The updater verifies only changed/new firmware and leaves SD data, PIN, device preferences and pairing records alone. This app's executable update.sh forwards to that same sibling updater. No automatic deployment is performed. Eject all visible Pico volumes, unplug and reconnect normally.

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.4"
./run.sh
```

The launcher uses a local venv, pinned pyserial 3.5 and the existing Arch gtk4/python-gobject packages. No root privileges are needed. Existing pairing is reused. For new pairing, connect and unlock first, open Settings → Companion PC → Pair computer on the Pico, click Pair on the app's Settings page, compare codes and approve. Revoke a computer in the Pico's settings.

Preview: `./run.sh --demo`. It opens no serial port. Toggle the simulated lock to see dummy metadata. Demo edits/generation can preview controls, but deletion, typing and submission remain disabled.

## Credentials

The list contains account names and usernames only, loaded through authenticated requests while unlocked. Search matches either field, including entries sharing a site. Select an entry to:

- Edit selected: opens Add/Edit for that target; only checked username/password fields change. Existing username is shown, password starts blank. Blank checked username clears it; blank replacement password is rejected. Site is retained on the Pico.
- Delete selected: shows a physical DELETE confirmation on the Pico; deletion is verified before success. It is not a forensic wipe and older encrypted snapshots can retain the entry.
- Type selected: choose username, password or both; each mode includes Enter. Combined typing sends username, Tab, password, Enter. Set 0–30 seconds of delay, default 5, to move focus to the correct field.

The Pico defaults to Reject. Rotate to Info and click to review username pages and (for typing) delay. Info cycles back to the account-name page. Rotate to OK and click to approve; long press rejects. A held button/release from the preceding screen cannot approve.

The typing countdown starts only after Pico approval. Progress updates do not focus the companion window. Move focus yourself, and remember Enter is automatic. At delay 0 output may start immediately. Encoder movement/click, app Cancel, locking or disconnection stops pending output; stopping midway can leave partial text. Auto-lock wins over the countdown, so use a timeout longer than the delay. Typed means all HID reports were sent, not that the correct field was focused or login succeeded.

Refresh entries reloads metadata and invalidates previous selections. Lists also reload after companion mutations. Local Pico changes can make a selection stale; refresh and choose again. Handles are tied to the list, storage generation and unlock/USB session, so an old selection cannot silently address a different entry after deletion. Active Pico editors/pairing/reset flows return Busy instead of being interrupted.

## Add/Edit and Settings

Add is unchanged: enter site, optional username and password, send, then approve physically. The Pico should be on its unlocked main menu. The generator checks the Pico's layout, generates locally with Python secrets, fills the masked field and never submits automatically. Choose length/groups under the collapsed Password generator control. See the prior release docs for the full generator rules.

Settings contains pairing, device status and Remember current typing delay. This persists only the delay selected beside Type selected, in a private host preferences file. Default is 5 if preferences are missing/corrupt. This is not an SD or vault-format change.

Site names for approval must be printable ASCII (max 32) on the current LCD. Metadata may display Unicode; rename a non-ASCII site on the Pico before using management actions. Username/password remain at most 64 characters and must match US/DE typing support. Username Info pages escape non-ASCII for reliable LCD review.

The v0.3.1 fix is retained: long PIN checks wait for one outstanding status reply without flooding the Pico or reconnecting. When status becomes locked, unknown or disconnected, the visible list/search/edit fields are cleared. Metadata is not deliberately saved to disk. Read status has normal latency; a compromised computer can retain anything already disclosed.

## Uncertain outcomes and trust

Updates, deletion and typing use the existing private CHECK_PICO marker before submission. Missing replies, disconnects or app crashes do not automatically repeat any action. Check the Pico and focused application before acknowledging I checked the result. Another action is blocked until acknowledgment; an action may already have completed. The marker contains no account names, usernames, passwords or requests. Pairing and typing preferences are stored separately under ~/.config/pico-vault-companion/.

The app never downloads stored passwords through the data API. HID typing intentionally delivers the chosen credential to the focused application. Every write/delete/type requires physical approval; no remote unlock or bulk password export is added. USB transport is unencrypted. Pairing keys are not hardware-protected, and a compromised paired host can retain metadata, read values entered/generated there and request actions. Use a trusted direct USB connection. Reliable memory zeroization, secure boot and resistance to offline PIN guessing are not provided by this release.

## Validation

137 firmware host tests and 72 desktop tests passed, including all 25 GTK tests. The launchers/updaters passed shell/help checks. Hardware acceptance is pending; no automatic deployment occurred.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Tests use dummy encrypted saves, simulated HID reports, the actual sibling firmware, GTK controls and temporary pseudoterminals. No physical Pico ports are opened. Host cryptography is required for the test AES adapter, not runtime. Hardware acceptance remains necessary: see [firmware checklist](../../Pico/v2.4/docs/v2.4.md) and [protocol](PROTOCOL.md).

Rollback: close this app, restore firmware v2.3 in maintenance with its updater, then run preserved PC/v0.3.1/run.sh. No data migration or SD format is needed.
