# v2.7.2 validation — 3 November 2026

- Final firmware suite: 174 tests passed in 13.196 seconds. Inherited tests were adjusted to exercise explicit saved Off instead of assuming absence means Off, and the reset check now expects On. Default-On output is tested for all three local modes. An additional test verifies permission/I/O failures retain confirmation. The focused preference suite also passed all ten tests.
- Companion v0.7: 115 tests passed in 41.753 seconds, including GTK tests, against explicitly preloaded v2.7.2 firmware fixtures. The loaded app.py path was asserted to belong to this release. No skips were reported. Companion sources remain unchanged.
- Changed Python sources parse and introduce no comments. The executable updater is byte-identical to v2.7.1; bash -n and --help passed. Inherited tests used temporary updater fixtures, not the live Pico.
- Copy manifests copied-files.json and changes-from-v2.7.1.json record SHA-256 hashes and copied/changed/added status. Earlier version-specific documents/manifests remain historical. Environments and caches are excluded.

## Behavior and compatibility

An absent /vault-typing.json now defaults On. Valid saved Off/On values are preserved. Malformed or unreadable files fall back Off. Factory reset restores On. Companion approval, preflight checks, Firefox restrictions, SD/encryption format and USB protocol are unchanged. Use v2.7.2/update.sh directly; the preserved companion v0.7 wrapper targets v2.7.

No firmware, real vault data, permissions or browser registrations were changed while preparing this release. Physical acceptance remains pending: verify the new default with dummy data, preserved saved Off, toggling/restart persistence and unchanged companion approval. Do not factory-reset a real vault to test this; host tests cover reset. See ../README.md.
