# Release archive migration validation

Prepared locally on 10 November 2026. The owner's latest instruction is **do not push yet**. Remote main remains at 6e15b68; no archive branches, release tags or GitHub Releases from this migration have been pushed or created remotely.

## Layout and provenance

- 19 documented numbered bundles cover all 16 preserved firmware versions and all 11 companion versions, combining compatible counterparts where documented.
- 18 past bundles have individual local archive branches and annotated tags; the current v2.8/v0.8 bundle stays on local main with its release tag.
- Unnumbered experiments/recovery tools are preserved on local archive/legacy with an additional archive tag.
- Main's top-level release directories are only Pico/v2.8 and PC/v0.8. Embedded baseline fixtures remain as originally shipped inside those packages.
- Archive source files and current implementation files are compared byte-for-byte to 6e15b68. Each archived root adds explanatory provenance, changelog, install/compatibility notes and checksums without modifying implementation files.
- Full original-tree documentation/history remains accessible through the original commit. Older documentation may refer to cross-version paths; archive notes explain where to find them.

## Downloads and future workflow

RELEASES.json lists release identifiers, source branches, tags and summaries. ARCHIVES.md and CHANGELOG.md provide the human-readable index. tools/releases.py verifies tags/branches, excludes private/runtime artifacts and builds source ZIPs with member hashes and external SHA256SUMS.txt. No network writes occur without --publish. RELEASING.md documents future archival, current-only main updates and explicit publication. Preparing the archives does not change repository visibility or install Pico firmware.

The original v2.8/v0.8 publication checks and test records are preserved in Git history at 6e15b68 and in the release's docs. Fresh current-only layout checks are recorded in RELEASE_PREPARATION.md after execution. Historical tests/hardware checks are not newly claimed by retrospective packaging.
