# Pico Vault Companion v0.4.1

UI refinement of v0.4, built in a separate folder by copying the previous release and editing only necessary files. Use with your existing firmware v2.4. No firmware update, new PIN, SD changes or re-pairing is needed. Previous versions are preserved.

## Launch

Close the old app, then run:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.4.1/run.sh"
```

The local virtual environment is prepared with pinned pyserial 3.5 and uses the existing system GTK 4/Python GObject bindings. Existing pairing, uncertain-action markers and typing-delay preferences are reused. No system/desktop configuration is changed. A port is opened only after Connect.

Preview without opening a serial port:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.4.1/run.sh" --demo
```

In demo, open Connection and use Demo: toggle lock to see dummy entries. Editing/generation can be previewed; submission, deletion and typing remain disabled.

## Connection sidebar

Click Connection at the upper left to slide the panel open. It contains device selection, Connect/Disconnect, pairing, firmware information and vault/connection status. Close it with Connection again, its close button, or Escape.

USB discovery refreshes automatically; there is no redundant Refresh USB button. Connect appears when a device is available. Disconnect remains available while connected, including while an action is pending. Pair this computer appears only when connected, unlocked and unpaired. If a remembered pairing needs replacing, expand Pairing options for Pair again; follow the Pico's existing physical pairing/forget workflow.

Connection and vault status are kept in the sidebar. Action progress, errors and uncertain-action warnings remain near the current work, so you can still see a pairing code or cancel an action with the sidebar open. No progress update brings the window forward or changes keyboard focus.

## Credentials

Use this page to browse/search, select an entry, request typing or request deletion. Typing/delete controls appear only when a usable entry is selected and no action or unresolved outcome blocks them. There are no Add or Edit shortcut buttons in this page.

Typing still needs Pico approval, then uses the remembered delay before emitting HID. Every typing mode includes Enter. Configure the delay in Settings; the selected-entry hint shows the current value. Delete still requires physical approval and verified storage completion. Nothing is automatically typed or deleted by selection alone.

The list refresh icon appears when refresh is usable. Use it after changing entries on the Pico or if a selection becomes stale. The complete metadata catalogue remains available to the Edit picker independently of the Credentials search filter.

## Edit

Open Edit directly; choosing something in Credentials is no longer part of the update workflow.

1. Leave the mode on Edit existing entry.
2. Choose the account/username in Entry to edit. The searchable chooser distinguishes entries with the same site.
3. Check Change username and/or Change password. Only checked fields appear. A checked empty username explicitly clears it; a replacement password must be nonempty. Stored passwords are never read or prefilled.
4. Request update appears when there is a valid change. Review the target/action on the Pico, use Info to check its username if needed, then approve physically.

Choosing a different Edit target clears the previous password draft, remasks it and resets the field-change choices. Changing the Credentials selection or filter does not change the Edit target or discard its draft. A refreshed catalogue, lock or disconnect invalidates the target; it must be selected again instead of silently pointing at another entry.

To add an entry, choose Add new entry in the Edit mode selector. Enter an account name and password; username is optional. Request new entry appears when the required fields are filled. The generator stays collapsed until opened and fills a masked field without submitting. Show password appears only for a nonempty password field and resets when that field is hidden or cleared.

Inline hints explain missing fields/selections. Invalid input produces visible feedback without sending a request.

## Contextual controls

- Cancel pending action is hidden while idle and after completion/error. It appears only for an actual queued/pending cancellable vault/pairing action. A cancellable catalogue load instead shows Cancel refresh. Acknowledgment and brief local password generation do not show an irrelevant Cancel button.
- After requesting cancellation, the button becomes Cancel requested… and cannot send repeated cancels while the result is pending.
- Pairing repair is collapsed under Pairing options instead of showing Pair again all the time.
- Settings contains typing delay and a Remember this delay button only when the value differs from the remembered preference.
- Empty, locked and unpaired states show short guidance instead of a collection of disabled action buttons. Action results are retained sensibly; a completed background refresh does not leave a false Loading state or Cancel button visible.

## Unchanged boundaries

Firmware, protocol and connection worker are byte-identical to v0.4. The long-PIN-check connection fix, physical approval, fresh target/generation checks, delayed HID, strict authenticated responses and persistent uncertain-action reminders are preserved. Metadata/private edit fields are cleared on observed lock, unknown status or disconnection. The app does not download stored passwords through the data API.

Canceling after output or a write has started can still leave an uncertain result. Inspect the Pico and focused application before retrying; no action automatically resubmits. USB is still unencrypted and needs a trusted direct connection. HID types into the currently focused application, and a compromised host can retain metadata or observe input. This UI patch adds no hardware/key-protection guarantees.

Full device workflows and security details remain in [the v0.4 release](../v0.4/README.md) and [unchanged protocol](PROTOCOL.md). Its old instruction to select an entry for editing in Credentials is superseded by the independent Edit picker above.

## Validation

**92 desktop tests passed, including all 45 GTK tests on the available display.** Launcher/updater syntax and help checks passed. No physical Pico connection or deployment was performed.

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.4.1"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

The tests exercise GTK sidebar placement/toggling, button visibility, independent edit selection, browser filtering, draft/reset behavior, actual request references, metadata clearing and the retained protocol/encrypted dummy-save/HID simulations. Real pyserial is tested through temporary pseudoterminals, including the busy-unlock regression. No test opens the physical Pico, changes real SD data or deploys firmware. The new layout still needs your visual/usability check on your desktop.

Runtime changes are limited to ui.py and version labels in __init__.py/__main__.py. Unrelated files are copied byte-identically; changes-from-v0.4.json records hashes. New/changed code adds no comments.

## Updater and rollback

Executable update.sh is copied unchanged and forwards to the existing ../../Pico/v2.4/update.sh. It remains available for explicitly installing that firmware in maintenance mode, copying/verifying changed files only and preserving data/preferences. Do not run it merely to install this app-only patch. Nothing deploys automatically.

Rollback: close this app and launch preserved ../v0.4/run.sh. Firmware, pairing and saved preferences remain compatible.
