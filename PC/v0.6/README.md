# Pico Vault Companion v0.6

Copied from v0.5; keeps its sidebar, separate Edit picker, contextual buttons, click-again deselection, 512-character fields and optional Firefox support.

## Changes

- Distinguishes unavailable/busy ports, access denial, USB communication/write timeout, internal errors and local pairing/action-record failures.
- A PC disk/permissions problem no longer automatically becomes a misleading USB disconnect or instruction to pair again. If an outcome marker cannot be written, no credential action is submitted. If clearing the marker fails after completion, the app keeps a check-required outcome rather than silently retrying.
- Missing firmware replies are reported as timeouts, not proof of a bad cable or outdated firmware. The existing locked-to-unlocked connection handling remains.
- Typing rejection/uncertainty refers to typing; storage results refer to saving/deleting. Pairing persistence failures identify Pico storage. Vault-full messages cover both the 24-entry and total encrypted-data size limits.
- Error messages do not include raw OS/internal/generator exception strings, credentials or PINs. Approved metadata and physical pairing codes still appear in their intended UI.

Backup/restore is not included. No protocol version change, browser behavior change or re-pairing is needed. This release also accepts v2.5/v2.5.1 capabilities, but v2.6 provides improved Pico-side messages and editing.

## Start

Close older app instances:

```sh
"/home/user/Projects/Bit warden analog/PC/v0.6/run.sh"
```

The launcher prepares its local environment if needed; GTK dependencies are unchanged. `./update.sh` forwards to `../../Pico/v2.6/update.sh`; use maintenance mode for firmware updates. See [firmware release](../../Pico/v2.6/README.md).

Existing Firefox v0.5 add-on/native-host installations work unchanged and still need temporary add-on reload after Firefox restart. Keep the registered helper directory in place. New installations can follow [Firefox setup](firefox/README.md). Nothing was installed in your browser automatically.

## Verification

From this directory:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests
```

Tests use dummy data and isolated storage, including failed local marker writes, uncertain outcomes and sanitized errors. See [validation record](../../Pico/v2.6/docs/validation.md). The owner confirmed v0.5 hardware operation; v0.6 hardware acceptance remains pending.
