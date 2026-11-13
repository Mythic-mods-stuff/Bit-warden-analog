# Release workflow

Main contains only the newest firmware and companion version folders. Preserve every numbered version in a documented GitHub Release with an immutable tag. Bundle documented compatible counterparts, including app-only or firmware-only patches. No archive branches are needed. Every release offers separate Firmware-vX.zip and Companion-vY.zip downloads with start guides and direct links; GitHub-generated Source code ZIP/tar.gz remains available for the complete tagged tree.

This checkout publishes Mythic-mods-stuff/Bit-warden-analog. Publication must follow the user’s latest authorization.

1. Copy the previous complete source into new version folders using filesystem copies. Edit only necessary files and preserve unchanged source/library bytes. Keep old releases in immutable tags before removing their old directories from main; original development workspaces may retain older folders locally.
2. Update usage/setup/rollback docs, CHANGELOG.md and .github/releases.json. Every preserved numbered version needs a record, release notes and a source tag. Do not invent original dates or historical test results. Keep only current useful documentation in main; do not carry forward duplicate historical reports or baseline copies.
3. Stage new source files, run `python3 tools/source_counts.py --write`, and include the refreshed README counts in the commit. `--check` must pass before release preparation or publishing. GitHub Actions refreshes the table on main and checks pull requests. Run appropriate firmware, companion and release-tool tests. Check source equality for packaging-only changes. Preserve bundled libraries, tests, executable update/launch scripts and relative updater paths. Never include live vault data, authentication records, environments or caches.
4. Commit locally. Create an annotated immutable tag for the new release. Existing tags must never be moved. To refresh packaging without changing app/firmware versions, use a new -source-rN tag and set previous_tag to the existing release tag so its GitHub Release can move to the new source snapshot while the original tag remains preserved.
5. Verify all local tags, build component ZIPs and prepare release-page notes without network writes:

```sh
python3 tools/releases.py --output /path/outside/checkout/release-notes
```

6. Only when the user authorizes publication, add --publish. The tool verifies origin/clean main, pushes main and immutable tags without force, creates/refreshes release notes and uploads the named component ZIPs. Only the current release is Latest. Uploaded hashes are verified against GitHub; duplicate whole-repository ZIP/checksum attachments are removed. It does not create archive branches or deploy firmware. Main may contain later documentation/release-tool maintenance commits only when the entire current firmware/companion trees still match the release tag; implementation/package changes require a new tag.

After publication, verify every registered release, tag and source archive, plus Latest and repository visibility. All 16 original firmware versions and all 11 original companion versions must remain represented, together with every new release in the registry. Unnumbered experiments/recovery tools remain in the archive-legacy-20261110 tag and original Git history; they are not numbered production releases.

Component ZIPs use a shared Bit-warden-analog/Pico/vX and Bit-warden-analog/PC/vY layout. Extract them into the same location when using both. Bundled libraries and executable modes are retained; tests, duplicate baselines, runtime records and administrative history are omitted. A packaged companion update wrapper is adjusted to its exact bundled firmware (including firmware patches), while app/firmware implementation bytes match their tag. Early prototype firmware has an explicit no-automatic-installer guide; versions predating the companion have no app asset.
