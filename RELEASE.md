# Firmware v2.8 + Companion v0.8

Custom typing sequences, folders, favourites, non-PIN cursor editing and authenticated companion locking.

This is a retrospective source release assembled on 10 November 2026 from the preserved numbered folders. Its tag identifies this documented snapshot, not an invented original release date. It is the current release.

## Contents and changelog

- Firmware: `Pico/v2.8/`.
- Companion: `PC/v0.8/`.
- Change: Custom typing sequences, folders, favourites, non-PIN cursor editing and authenticated companion locking.
- Preserved original source, bundled libraries and available release documentation/tests. Existing documentation may describe historical cross-version paths.

Read the [firmware documentation](Pico/v2.8/README.md). Read the [companion documentation](PC/v0.8/README.md). Older cross-version references can be found in the [original complete tree](https://github.com/Mythic-mods-stuff/Bit-warden-analog/tree/6e15b68c1441f82d843989749167507f18ebd6f6).

## Install and compatibility

For an existing compatible vault, close the companion, hold the encoder button while connecting USB to enter maintenance, then run from the bundle root:

```sh
./Pico/v2.8/update.sh --dry-run
./Pico/v2.8/update.sh
```

Use --target for a different CIRCUITPY mount point. Eject drives and reconnect normally. Use the firmware updater directly: a preserved companion wrapper can target the original base firmware rather than a later firmware patch.

On native Arch Linux with Python, GTK4 and PyGObject installed, start `./PC/v0.8/run.sh`. Close other companion instances first. Follow this version's pairing/setup documentation. No remote PIN entry is implied.

Do not downgrade a live vault without checking storage/protocol compatibility and preserving a known-good backup. Firmware before v2.8 rejects snapshots containing v2.8 folder/favourite/sequence metadata. Prototype-to-v2 upgrades require the documented explicit import/recovery process, not simply copying files. No reset, SD formatting or automatic installation is performed by downloading this archive.

## Validation and integrity

Selected source files are byte-identical to the preserved repository snapshot. CHECKSUMS.sha256 records the source/documentation bytes in this bundle. Original validation records are historical; old suites and hardware acceptance were not rerun for this packaging pass. The current v2.8/v0.8 published layout previously passed 186 firmware tests and 126 companion tests, including GTK tests. No device was flashed. GitHub-generated source archives include this release tree; the attached ZIP contains the same selected release files and documentation, plus checksums. SHA256SUMS.txt verifies the attached ZIP.
