# Rollback from v2.8

Before changing firmware, preserve a known-good backup using your established backup process. Treat all vault snapshots and device secrets as sensitive. The ordinary updater neither deletes nor rewrites them.

Old three-field entries remain readable by v2.7.2. Once you save folder, favourite or sequence fields, older firmware rejects that snapshot even though its encryption and PIN are unchanged. Updating only the companion does not add metadata to the SD card. A normal downgrade does not remove fields.

Keep v2.8 installed if your current vault contains extended entries. For a deliberate downgrade, restore a verified pre-metadata backup through the established recovery process, accepting the loss of subsequent changes, before relying on v2.7.2. Never assume an older firmware's recovery/fallback to another snapshot includes your newest edits. Do not format or reset a live vault to test this.

For a vault known to remain compatible: close the app, enter maintenance, run the preserved v2.7.2/update.sh --dry-run and then update.sh, eject drives and reconnect normally. Use companion v0.7. An unused entry_options.py file may remain; it is harmless. A downgrade cannot undo completed writes or characters already sent to a focused application.
