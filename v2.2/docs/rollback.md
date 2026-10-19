# Roll back v2.2 to v2.1

Close the companion, reconnect in maintenance mode, then run the preserved `v2.1/update.sh`. Eject all Pico volumes and cold reconnect. Use the preserved `companion-app/run.sh` for desktop v0.1.

Boot.py and the vault schema are unchanged between v2.1 and v2.2. Existing entries and settings need no migration; do not format the SD. The updater leaves unused pairing.py and pairing records alone. If you want to revoke the PC before rollback, use the unlocked v2.2 companion settings first.

For older boot-profile changes (v2.02), follow the preserved older release's rollback instructions. Never restore old credential snapshots merely to downgrade the firmware unless you deliberately accept losing newer entries.
