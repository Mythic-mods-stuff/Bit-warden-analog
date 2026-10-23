# Pico Vault Companion v0.3.1

Fix for the companion disconnecting when the Pico is unlocked while connected. Copied from v0.3 using commands, with the previous release preserved. Firmware remains v2.3; no Pico update, new PIN, re-pairing or SD changes are required.

## Launch this version

Close the old companion app, then run:

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.3.1"
./run.sh
```

Connect while the vault is locked and unlock normally on the Pico. During a long PIN check, the app may show Connected · waiting and Unknown instead of stale vault status. It keeps the same USB session open, then resumes normal status when the reply arrives. Disconnect still stops the worker promptly. A physical USB removal or actual I/O error is still reported as a connection loss.

The launcher uses its own local virtual environment, pinned pyserial 3.5, and the existing system GTK 4/Python GObject packages. Existing pairing and outcome markers under ~/.config/pico-vault-companion/ are reused. This app does not open a serial port until you click Connect. Demo preview: `./run.sh --demo`.

## What changed

The old status loop sent a new request after every four-second reply timeout. PIN derivation on the Pico blocks its application protocol polling, so these requests could accumulate while it was busy. A slow or full transport buffer could then cause the companion to report USB connection lost. A simulated busy-device test reproduced that failure with the old client.

The new client keeps at most one status request outstanding. A timeout means waiting for the same request ID and retaining partial response bytes, with no new status transmission. The worker resumes reading that reply before processing queued commands. It does not reopen the port, repeat hello, change the pairing challenge or clear serial buffers during the wait. Waiting continues until a reply, explicit disconnect or real transport/protocol error.

Only public status reads get this resume behavior. Credential submission and pairing/update commands retain their original timeouts and are not automatically resent. Initial connection retains the existing bounded hello-handshake attempts. Existing authenticated replies, physical approvals, uncertain-save reminders, password handling and strict response validation remain in force. Remote traffic still does not extend the Pico's auto-lock.

Changed runtime files: vault_companion/protocol.py, device.py, __init__.py and the CLI version label in __main__.py. UI, generator, pairing storage, outcome markers, dependencies, run.sh and update.sh are copied byte-identically. A changed/unchanged file manifest is in changes-from-v0.3.json.

## Validation and hardware check

56 desktop tests passed, including all 17 GTK tests, the existing encrypted dummy-save/update tests, and eight new regression checks. Coverage includes a simulated 20-second unlock pause across multiple status timeouts, partial reply preservation, no overtaking commands, manual/physical disconnects, and a delayed reply over a real pyserial pseudoterminal. No test connects to the physical Pico or changes SD data. Real-device confirmation is still needed.

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

To check on your Pico:

1. Connect in the app while the vault is locked, then unlock it. The app should stay connected and display Unlocked afterward.
2. Lock and unlock again while keeping the app connected. Test a wrong PIN followed by a correct one as well.
3. During a long check, try Disconnect. The app should disconnect promptly and remain responsive.
4. Reconnect and verify pairing and an approved dummy save/update still work. For any uncertain save, inspect the Pico before retrying as before.
5. Removing USB should still report a genuine disconnect; the app does not automatically reconnect or replay requests.

Full v0.3 workflows and security limits: [previous release README](../v0.3/README.md). USB traffic remains unencrypted and requires a trusted direct connection. No security or hardware-protection claims are added by this fix.

## Included updater and rollback

The executable update.sh is copied unchanged and forwards to ../../Pico/v2.3/update.sh. It remains available for explicitly installing the matching firmware in maintenance mode, copying/verifying changed files only and leaving data/preferences alone. You do not need to run it for this desktop-only fix. Nothing is deployed automatically.

To roll back, close this app and launch ../v0.3/run.sh. Firmware and stored records are unchanged.
