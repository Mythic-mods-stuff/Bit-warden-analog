# Roll back v2.4 to v2.3

Close the companion, connect in maintenance, run preserved Pico/v2.3/update.sh, eject all Pico volumes and cold reconnect. Use PC/v0.3.1/run.sh. Boot.py, the vault schema and pairing records are unchanged, so no SD format or migration is needed.

An extra unused management.py may remain. Do not restore an older credential snapshot merely to downgrade unless you deliberately accept losing newer edits. Check any uncertain output/write on the Pico and destination before manually retrying; a downgrade cannot undo HID output or a completed deletion.
