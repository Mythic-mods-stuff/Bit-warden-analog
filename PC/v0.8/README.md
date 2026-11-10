# Pico Vault Companion v0.8

Copied from v0.7, paired with firmware v2.8. Adds per-entry sequence editing, folders, favourites and Lock Pico now. Existing connection/pairing guidance and Firefox helper code are retained.

## Use

```sh
./check-setup.sh
./run.sh
```

Close older app instances first. The launcher creates a local virtual environment; GTK4/PyGObject remain OS dependencies. See [setup and permissions](docs/setup.md). Never run the companion as root.

After unlocking on the Pico, refresh the catalogue. Search includes folders; folder and favourite filters narrow the list and favourites sort first. Edit an entry and enable Change folder, favourite or sequence to save metadata without re-entering its password. Folder names are up to 20 printable ASCII characters without outer spaces. Empty means Unfiled.

Build a sequence from Username, Password, Tab and Enter using Add step / Remove last, or edit the comma-separated tokens. There must be 1–12 steps including a credential field. Example: username, tab, password. Select Saved custom sequence when requesting typing; no Enter is added implicitly. Firefox focus must be Off for custom sequences. Existing combined typing can still use the unchanged Firefox helper. Writes and typing require physical approval on the Pico; the focus delay is retained.

Lock Pico now uses the authenticated pairing and works even while busy. It clears the displayed catalogue and drafts and requests immediate device locking. A successful confirmation means the Pico cleared its session; a disconnected device cannot confirm the request. Already sent keystrokes/completed writes remain. Unlocking is only on the Pico.

## Firmware update and compatibility

Close the app and connect in maintenance mode by holding the encoder button while connecting USB. Run:

```sh
./update.sh --dry-run
./update.sh
```

These forward to ../../Pico/v2.8/update.sh; --target is supported. Eject drives and reconnect normally. The updater preserves vault data, PIN, pairing and preferences. **Earlier firmware cannot read entries once the new metadata is saved.** See [firmware instructions](../../Pico/v2.8/README.md) and [rollback limits](../../Pico/v2.8/docs/rollback.md). Basic operations remain available with the old capability list; new controls require v2.8.

Existing Firefox host registrations remain compatible: keep their directory. Do not rerun the installer just for this update. Temporary add-ons need reloading after Firefox restarts. New installations: [Firefox instructions](firefox/README.md).

See [protocol](PROTOCOL.md), [validation](../../Pico/v2.8/docs/validation.md) and [SHA-256 copy comparison](changes-from-v0.7.json). No password download, remote unlock, local credential cache, automatic device install or publication is introduced.
