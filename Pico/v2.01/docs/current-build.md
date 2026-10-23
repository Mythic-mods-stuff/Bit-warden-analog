# v2.0 review build

Local implementation only. No code was deployed to the Pico, no serial command was sent, no card was imported or formatted, and no real device data was read during implementation. The original `Backups/Alpha v1.1/` and frozen `Pico/v2/baseline/v1.1/` are unchanged.

## Requested changes

The owner changed the proposal to require Enter after single-field typing, username -> Tab -> password -> Enter for combined typing, and Factory reset erasing the entire SD card. The code lives in `Pico/v2/firmware/`. This supersedes earlier instructions to preserve unrelated SD files during reset. It is a review build, not yet a validated release.

## Implemented behavior

- One event loop, cached four-line LCD renderer, debounced button input, and separate display-independent screen models.
- Menus remember selection; warning screens default to Cancel. Rotation/click/hold are distinct. A long press does not emit a click on release.
- Locked UI exposes Unlock and Device information. No account names are shown before unlocking.
- New vault PINs are 6–10 decimal digits, entered twice. Select digits, Delete, and Done; hold cancels. Existing 1–10 digit PINs can be used for explicit v1.1 import.
- Credential add/edit uses character groups; password input is masked. Site/user/password limits are 32/64/64 characters. Maximum 24 entries, subject also to the bounded encrypted payload size.
- Credential browsing is sorted, with View username to distinguish similarly named entries. Edit requires Save; delete requires a second confirmation.
- Every typing action has a separate confirmation defaulting to Cancel. A field sends its contents then Enter. Combined output sends username, Tab, password, Enter. Entire output is preflighted before sending. Sending uses incremental key reports and releases keys on completion/error; an error or cancellation can leave partial output on the host.
- US and ISO German mappings cover the editor's applicable characters; unsupported characters are rejected before output. German mappings, dead keys, Caps Lock interactions, OS remapping and timing need real-host testing. Caps Lock should be off during acceptance testing.
- Default auto-lock is 120 seconds; 30/60/120/300/600/Off are available. Lock discards draft/input/key/credential references and pending output. Import plaintext is also subject to timeout. CircuitPython cannot guarantee that discarded strings or key material are zeroized.
- Failed attempts cause escalating delays up to 60 seconds. Two verified counter records on Pico flash retain conservative state across reboot. There is no permanent five-attempt lockout, CDC lockout-reset command, or companion API. Counter writes consume flash endurance; this is an experimental mechanism, not hardware-enforced rate limiting.
- USB de-enumeration locks an open session and cancels pending output. USB power loss restarts the device; no HID is sent automatically on reconnect.

## Encryption and storage

All KDF, AES encryption/decryption, HMAC creation/checking and credential operations execute on the Pico's RP2040. The SD card is passive storage. No plaintext credential export or plaintext temporary file is used. The salt, KDF parameters, PIN verifier, generation and nonce are public snapshot metadata. No vault key is intentionally persisted on either medium.

`crypto.py` retains the v1.1 HMAC/PBKDF2 primitives, AES-256-CTR, and encrypt-then-HMAC-SHA256, using fresh 16-byte random salt/nonce material via `os.urandom`. The v2 MAC binds version-specific domain, generation, KDF iterations, salt, verifier, nonce and ciphertext. Authentication precedes decryption. The KDF remains 4,000 iterations pending Pico latency measurements. Short PINs still permit offline guessing of copied snapshots; this is not a hardened password manager.

V2 files are `/sd/pico-vault/vault-a.json`, `vault-b.json`, and `write.pending`. Each snapshot holds both credentials and settings in its encrypted payload. A save writes to the alternate slot, reads it back, authenticates/decrypts it, and compares the payload before reporting success. A pending record, damaged snapshot, conflicting metadata, or authentication failure does not silently select an older copy. The locked UI instead offers explicit recovery of an authentic copy. Recovery may lose the latest changes. There is no protected monotonic counter and no resistance to replay of a complete older storage image.

Missing/incomplete existing vault data does not become automatic first-time setup. Explicit import reads the v1.1 data without rewriting it, requests a new v2 PIN, then writes a verified v2 snapshot. Original v1.1 SD files remain until full-card reset; firmware rollback does not migrate new v2 edits back into those old files. The prior generation may retain deleted entries inside ciphertext until it is overwritten.

## Factory reset: entire SD filesystem

Reset requires an unlocked session: Settings -> Factory reset -> Erase ALL files -> fresh three-second hold. The warning explicitly includes unrelated files. The code writes and reads back two reset markers on Pico flash before touching the SD filesystem. It then unmounts `/sd`, invalidates the SD's old sector-zero partition/boot metadata, calls `storage.VfsFat.mkfs` on the SPI `sdcardio.SDCard` object, and mounts it again. It never calls `storage.erase_filesystem`, never passes the Pico flash device to mkfs, and never formats a Linux device path.

The new SD filesystem must be empty, pass a write/read/delete probe, and be empty again. Authentication counters are reset, then Pico reset markers are removed. Only then does the UI report verified format completion and prompt for a new PIN with default settings.

A failed marker write prevents formatting. Failed format/verification/counter reset/marker cleanup retains pending state as far as the underlying flash filesystem permits. On reboot, even one empty or corrupted reset-marker file blocks vault access. The user must freshly confirm another whole-card format; the device never automatically formats a possibly swapped card. Cancel leaves the interrupted reset blocked for later review.

This is whole-card filesystem reinitialization, not an overwrite of every data sector, a certified SD secure-erase operation, or cryptographic erasure. Forensic recovery, retained SD blocks, external backups, and power-loss damage to either filesystem remain possible. FAT flush/readback checks are not an absolute durability guarantee. The installed CircuitPython build's mkfs behavior and 64 GB card support require hardware validation.

Reference: [CircuitPython 10 storage API](https://docs.circuitpython.org/en/10.0.x/shared-bindings/storage/index.html) and [USB enumeration status](https://docs.circuitpython.org/en/10.0.x/shared-bindings/supervisor/index.html).

## USB maintenance and deployment review

Normal boot exposes the HID keyboard, disables CDC and the CIRCUITPY USB drive, and makes Pico flash writable to the application for counters/reset markers. Hold the encoder button while powering up to expose CIRCUITPY and the console for maintenance. The application detects maintenance mode and does not mount/open the vault. CDC data is disabled in both profiles. Maintenance is a convenience, not protection from physical access or firmware replacement.

Do not deploy until the owner reviews this code and authorizes hardware testing. In particular, review the boot profile change: CIRCUITPY disappearing on normal boot is intentional, and recovery depends on the encoder button at power-on or CircuitPython's recovery facilities.

For an authorized deployment: keep the original rollback bundle; power down and remove the dummy SD card; copy the contents of `Pico/v2/firmware/` to CIRCUITPY, including `vault_app/` and `lib/`; safely unmount and power down. First test maintenance entry without an SD card. Then test normal mode and the unchanged hardware wiring with the approved dummy card. Never connect separate host and Pico writers to the same card concurrently. No new libraries or firmware runtime upgrade is required for the device.

## Verification and remaining limits

Current local result: 32 host tests passed. All new Python sources parsed successfully, and SHA-256 checks confirmed the original and frozen v1.1 files remain unchanged. No Pico-side behavior or actual SD formatting has been tested.

Run from the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s Pico/v2/tests -v
sha256sum -c Pico/v2/docs/baseline.sha256
```

Host tests require Python's standard `unittest` and the installed `cryptography` package. The test-only aesio adapter uses host AES; it does not substitute for on-device tests of CircuitPython's implementation. Tests use only temporary directories and dummy values. They cover reference KDF/MAC outputs, authenticated round trips and tampering, legacy import, interrupted snapshot writes and explicit recovery, reset failures/markers, whole-SD versus Pico target isolation, UI events, timeouts, and exact Enter/Tab report sequences.

Pending hardware acceptance: Pico memory usage and maximum practical vault size; KDF/UI latency; SD identity/format/mount behavior; 64 GB FAT formatting; encoder detents; USB maintenance entry and runtime write ownership; US/DE punctuation and dead keys; safe HID cancellation; controlled power interruptions. Inspect LCD bus voltage compatibility before further bench work. No production-security claim is made for this build.
