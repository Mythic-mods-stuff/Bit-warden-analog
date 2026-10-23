# Pico Vault Companion v0.3

Native Python/GTK 4 app for Arch Linux. Copied from v0.2, preserving the previous app in `../v0.2/`. New: updates for a credential selected on the Pico, layout-aware password generation, explicit approval/save progress and a persistent uncertain-save reminder. Use firmware `../../Pico/v2.3/`; no new hardware is needed.

## Install and launch

Close the previous app. Connect the Pico in maintenance mode by holding the encoder button while connecting USB, then release it:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.3"
./update.sh --dry-run
./update.sh
```

Only changed/new firmware is copied and verified; SD data and device preferences are left alone. The executable update.sh in this app folder forwards to the same sibling firmware updater. Nothing deploys automatically.

Eject all visible Pico drives and reconnect normally, then:

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.3"
./run.sh
```

The launcher uses a local virtual environment with pinned pyserial 3.5. GTK 4 and Python GObject bindings come from Arch's gtk4 and python-gobject packages, already installed on this development PC. Serial access uses existing user permissions (usually uucp on Arch); do not run as root or make devices world-writable. Close serial-console applications before connecting.

Preview with `./run.sh --demo`. No serial port opens. The generator works locally in simulated US layout; pairing, submission and acknowledgment are disabled.

## Pair, add and update

Connect first, then unlock physically. Existing v0.2 pairing is retained. For a new pairing, open Settings → Companion PC → Pair computer on the Pico, click Pair in the app, compare the six-digit codes and approve physically. Revoke a PC from the Pico's companion settings.

Add credential retains the previous workflow: return the Pico to its unlocked main menu, enter site/optional username/password, send, review and approve on the Pico.

For an update:

1. On the unlocked Pico select the intended entry and choose Update from PC.
2. In the app select Update selected entry.
3. Check Change username and/or Change password. Only checked fields are submitted. A checked blank username clears it; a checked blank password is rejected. The site remains unchanged on the Pico. No old field values are read or prefilled.
4. Send update for approval. On the Pico check the complete account name and changed field names, rotate from Reject to Approve and click. A long press rejects. A fresh release is required before the approval screen arms.
5. Wait for Waiting for approval → Saving → Verified. The password field is cleared after verified success and on disconnection.

Windows expire after 60 seconds from physical opening, or earlier on auto-lock/disconnect/cancellation. Reopening requires selecting the entry again. The target is bound to a fresh token, selected index and vault generation, so delayed requests cannot silently move to a newly selected entry. Account names used in confirmation must be printable ASCII (max 32); username/password remain max 64 and must be compatible with the Pico's selected layout. Duplicate site/exact-username combinations are rejected. Full vaults can update existing entries without adding another.

## Password generator

Choose length and character groups, then Generate password. The connected, paired, unlocked Pico supplies its US/DE keyboard layout through an authenticated request. Generation runs locally with Python secrets, fills the masked password field and does not submit it. In update mode it explicitly selects Change password. Failed generation leaves the current field untouched.

Default length: 16; maximum: 64. Each selected group available for the layout must occur at least once. German characters are included only with DE. Symbols include space. Choosing a length shorter than the number of available selected groups fails with a message. A single selected group permits lengths down to 1; those weak choices are available for experimentation, not recommended for actual passwords. Change the Pico layout before generating if needed. If it changes afterward, save preflight can reject the generated value.

The algorithm follows the rejection-sampling style in the official [Python secrets recipes](https://docs.python.org/3/library/secrets.html). No predictable RNG fallback is used.

## Uncertain outcomes

Before sending credentials, the app writes a private CHECK_PICO marker beside its pairing record under `~/.config/pico-vault-companion/`. It contains no credential text, key or account name. If it cannot write the marker, submission stops. A verified result or confirmed rejection/cancellation clears it. Timeouts, crashes and lost replies leave the marker for the next connection, even after restarting the app.

Inspect the vault on the physical Pico, then click I checked the Pico. This acknowledges the local reminder and permits another submission; it does not delete, repair or remotely inspect an entry. Automatic resubmission is never performed. Generating a password or pairing can still be done while the reminder is present. Losing/removing the desktop configuration can remove the marker; older app versions do not enforce it. Cancellation after approval may arrive after a completed write, so always check uncertain outcomes before retrying.

## Boundaries and validation

Validated: **120 firmware tests and 48 desktop tests passed**, including all 17 GTK tests on the available display. No hardware tests or deployment were performed.

No stored-password reading, account listing, export, remote unlock, lockout reset or remote HID typing is added. Standalone operation is preserved. The generator reads only the layout; update preparation returns only an opaque ticket and layout. Every credential write still requires physical approval.

HMAC authentication is retained, but USB transport is unencrypted. Use a trusted direct USB connection. Pairing keys are not hardware-protected, and a compromised desktop sees anything entered/generated there. Clearing references does not guarantee memory zeroization. See [protocol](PROTOCOL.md) and [hardware acceptance](../../Pico/v2.3/docs/v2.3.md).

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v
```

Tests exercise the actual sibling firmware protocol, verified encrypted dummy writes, target binding, omitted/cleared fields, lost replies, persistent reminders, layout generation and GTK controls. Existing pyserial pseudoterminal coverage remains. The test-only AES adapter requires host cryptography; runtime does not. GTK checks require a usable display. No physical Pico ports are opened by tests and no firmware is deployed automatically.
