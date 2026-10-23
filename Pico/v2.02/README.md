# Pico password vault v2.02

Created with `cp -a -- v2.01 v2.02`, then patched only where needed. Earlier versions remain untouched. Full device files, libraries, tests, baseline backups, and the executable `update.sh` are included.

## Random username and password

When adding or editing a credential, the username and password character-group menu now includes **Random**, alongside abc, ABC, 123, Symbols, and German.

1. Select Random.
2. Rotate to choose the length, starting at 10 characters.
3. Click to generate and replace the current field.
4. Edit, regenerate, or select Done to continue; Save still controls whether the credential is stored.

Hold on the length screen to return without changing the current text. Passwords remain masked. The generator uses the Pico's existing `os.urandom` source through `crypto.random_bytes`; no desktop app, wireless connection, clock seed, or weak fallback is used.

Following the owner's choice, generation uses only characters supported by the configured keyboard layout. Every result includes at least one character from every supported group:

| Layout | Groups | Length range |
| --- | --- | --- |
| US | lowercase, uppercase, digits, symbols | 4–64 |
| German | lowercase, uppercase, digits, symbols, German | 5–64 |

The minimum allows all groups to appear; it is not a recommendation to use very short passwords. The Symbols group includes spaces. No random option is offered for account names or PINs.

## Upgrade

Connect the Pico in maintenance mode by holding the encoder button while connecting USB, then run:

```sh
cd "/home/user/Projects/Bit warden analog/Pico/v2.02"
./update.sh
```

For a read-only preview, run `./update.sh --dry-run`. The updater checks CIRCUITPY, copies only changed/new firmware, verifies hashes, and preserves vault data and device preferences. Eject both visible drives and reconnect without holding the button after completion.

Upgrading from v2.01 changes only `vault_app/app.py`, `vault_app/screens.py`, and `vault_app/settings.py`, plus the new `vault_app/generator.py`. Boot, USB profiles, maintenance SD preference, encryption format, storage, HID behavior, and libraries remain unchanged. No PIN change, vault migration, or SD reset is needed.

New and changed code contains no comments. Unchanged files, including `update.sh`, are copied byte for byte with their existing contents.

## Verification

74 host tests passed. Hardware generation speed, encoder interaction, and actual HID output still need Pico testing. Nothing has been deployed or erased by the agent.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s Pico/v2.02/tests -v
```

Read [the release and hardware checks](docs/v2.02.md). `docs/changes-from-v2.01.json` records per-file hashes for copied, modified, and new files. Other inherited documents describe earlier releases.
