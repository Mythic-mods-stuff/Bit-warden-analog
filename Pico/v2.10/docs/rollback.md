# Rollback from v2.10

Keep a tested off-card backup and its PIN. Existing three-field entries and v2.8 metadata remain readable without conversion, but saving typing_layout/typing_delay or dictionary wait steps makes that payload incompatible with v2.8. Do not downgrade a vault containing them. A backup retains the PIN and contents at the time it was made; using an older backup loses newer edits.

If the redesigned LCD is difficult to use, return to v2.9 with its release updater while preserving the SD card and settings. Complete any staged PIN change/restore with v2.10 first. Never remove replace.pending, replacement.json or write.pending to suppress recovery. In explicit saved-copy recovery, the new/backup PIN can finish the staged replacement. The old PIN works only while an authentic old snapshot remains. The host tests simulate file-write boundaries, not all physical SD/FAT failures.

Only downgrade a vault known to contain a compatible payload and no unfinished transaction, using the preserved v2.8 updater in maintenance and a compatible companion. A completed PIN change keeps its new PIN; it is not undone by firmware rollback. Old backups still require their old PIN. Do not format a live vault to test rollback. Extra unused Python modules left by the nondeleting updater are harmless. Already sent keys/completed writes cannot be undone by downgrading.
