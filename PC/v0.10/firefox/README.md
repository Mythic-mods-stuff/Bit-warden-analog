# Firefox focus helper

This optional development add-on focuses inputs without reading their values. It is needed only when the Pico's Firefox focus setting is On. No browser profile or host registration was modified during development.

An existing v0.5 helper installation is compatible. Keep it registered; its directory must remain available. This installer intentionally refuses to replace a different existing registration.

## Install for testing

1. Close older companion versions and start companion v0.10 normally.
2. For a new installation only, register the native helper explicitly from the companion release directory:

```sh
./firefox/install-host.sh
```

3. In Firefox open `about:debugging#/runtime/this-firefox`, choose **Load Temporary Add-on**, and select `manifest.json` in this directory. Normal HTTP(S) pages and local file pages are supported; Firefox internal pages are not.
4. On the unlocked Pico enable **Settings → Firefox focus: On**.
5. In the companion choose combined typing and a delay; approve on the Pico, then focus the username input before the delay ends. Leave Firefox focused while it types.

The temporary add-on is removed on Firefox restart; load it again for the next session. A permanent normal-Firefox release needs Mozilla signing. Native messaging registration and permitted extension IDs follow [Mozilla's native messaging documentation](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/Native_messaging).

The registration is `~/.mozilla/native-messaging-hosts/pico_vault_focus.json`, extension ID `pico-vault-focus@local`. It points to this release's executable native_host.py; keep this directory in place. The installer refuses an existing different manifest. Snap/Flatpak Firefox or a custom profile installation can require different native-host access; this build targets native Arch Firefox.

## How fields are selected

Start with focus on a visible, enabled, writable text/email/tel username input. Password candidates must be visible writable `input[type=password]` fields in the same form; new-password fields are excluded. Prefer a unique current-password autocomplete field, otherwise choose minimal DOM tree distance. Equal best candidates are rejected. Before password output the original username must remain focused and the chosen password field must still be valid. Existing text is selected for replacement, never read by the helper.

The current helper handles the top frame only. Iframes, shadow DOM, multi-step pages, custom controls and ambiguous layouts can fail. Field length limits are checked before output. Focus/window/tab/URL changes can stop typing, but checks cannot eliminate races or protect against a compromised computer/page. Do not switch applications mid-output. No guarantee is made for every login form.

The add-on requests page access to validate and focus inputs automatically. Review manifest.json, focus.js and background.js before loading if desired. It has no credential download API. The Python bridge uses a private same-user Unix socket under `~/.config/pico-vault-companion/focus-runtime/`, not a network listener. Commands carry an operation ID and lengths; no passwords or field values are sent. Same-user hostile processes and a compromised browser remain outside this protection boundary.

If the helper is absent or validation fails, assisted typing stops without Tab fallback. If username output already began, the result can be uncertain. Inspect the page before acknowledging/retrying. To use standalone combined typing again, disable Firefox focus on the Pico.

## Remove

Disable the Pico setting first. Remove the temporary add-on in about:debugging. If the native-host manifest still points to this directory, delete only that manifest. The helper does not change browser preferences or the example website.
