# Password Vault v2 workspace

The local v2.0 review build is implemented in `firmware/`. It has not been deployed or verified on hardware. See [the current build notes](docs/current-build.md).

The owner confirmed that `Backups/Alpha v1.1/` is the working prototype and that credentials on the current SD card are dummy data. On capture, all 30 baseline files matched the mounted Pico at `/run/media/user/CIRCUITPY` byte for byte, including 26 library files. The boot report identifies CircuitPython 10.3.1 on the original RP2040 Pico.

## Layout

- `baseline/v1.1/`: frozen, independent file copies for rollback; do not edit.
- `firmware/`: new review firmware, including `code.py`, `boot.py`, `vault_app/`, and the verified library bundle.
- `docs/`: baseline inventory, dependencies, development decisions, and rollback instructions.
- `tests/`: staged host and real-hardware acceptance checklist.

The original `Backups/`, `stuff/`, and `code_old_ver/` directories remain untouched. No SD credential files were copied. The backup's `sd/placeholder.txt` is just a mount-point placeholder, not a backup of the physical card.

## Verify the baseline

Run from the project root:

```sh
sha256sum -c Pico/v2/docs/baseline.sha256
```

The manifest intentionally covers the frozen baseline, not future development changes. See `docs/baseline-manifest.json` for capture time, original Git commit, file sizes, and hashes. Preserve an additional copy of `baseline/` and the manifests outside this workspace before deploying a change; a second directory on the same disk is not an independent-media backup.

## Authorization boundary

The owner requested the new code locally, automatic Enter after field/combined typing, and factory reset of the entire SD card. Deployment, import on the actual card, and destructive hardware testing still require the next authorization. Do not run `stuff/vault_recovery.py`: its reset command changes authentication metadata.

At baseline capture Linux reported `/run/media/user/4A21-0000` as exFAT and read-only. The owner reports that the Pico can write its SD card through SPI. Host volume identity and Pico-side filesystem behavior still need hardware verification; do not require or force host write access.

Read `docs/baseline.md`, `docs/development-plan.md`, and `tests/README.md` before further work.
