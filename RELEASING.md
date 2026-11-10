# Release workflow

Main contains only the current firmware and companion version folders. All numbered prior versions are preserved in frozen release tags, individual archive branches and documented downloadable releases. The repository keeps its existing visibility. There is no separate public branch. Original owner development folders may retain all versions locally.

The current migration is **prepared locally, not published**. The owner's latest instruction is to hold all pushes and GitHub Release creation. The commands below distinguish preparation from publication; their presence does not authorize running the publishing command.

## Naming and scope

- Bundle identifier: v2.8-v0.8; firmware-only example: v2.02.
- Frozen tag: release-v2.8-v0.8.
- Historical branch: archive/v2.7.2-v0.7. Historical branches point to their release tag's commit; do not change them later.
- Current bundle stays on main with its frozen tag. When a new release replaces it, give that prior tag its archive/<bundle-id> branch.
- Companion-only patches get their own bundles with the same documented firmware. Firmware-only patches reuse the compatible companion. Do not infer compatibility merely from similar version numbers.
- Unnumbered experiments/recovery tools live on archive/legacy and are not numbered GitHub Releases.
- RELEASES.json is the machine-readable registry. ARCHIVES.md is the human-readable index. Original complete source is still in Git history at 6e15b68.

The 19 initial release bundles are retrospectively packaged on 10 November 2026. They do not claim reconstructed original release dates. Older implementation files remain byte-identical. Inherited documentation can refer to older sibling directories; use the original tree or archive links to consult those. Historical host tests and hardware acceptance are not automatically repeated or newly certified by packaging.

## Preparing the next release

1. Begin from the current main. Copy its complete firmware/app directories into new version directories using filesystem copies, excluding environments, caches and runtime/private records. Edit only necessary files and retain byte-identical copies of unchanged source and libraries.
2. Keep the previous current tag. Change its registry branch from main to archive/<id>, append a new record with branch main, and set current to the new identifier. Keep the original records/tags stable. If only one component changes, retain the compatible other component and give the bundle a new identifier.
3. Preserve the old source before removing its directories from main. The existing previous-current tag must resolve successfully. Create its archive branch from that frozen tag if absent: git branch archive/<old-id> <old-tag>. Refuse a conflicting existing branch; do not reset or force it. Main's final source tree must have only the new current release directories.
4. Update README, RELEASE.md, release.json, CHANGELOG, ARCHIVES, RELEASES, source counts, copy manifests, setup/update paths and validation. Release notes must state behavior, installation/compatibility, rollback limits and what was actually tested. Preserve executable modes and relative updater paths. Do not deploy hardware or alter browser registration during packaging.
5. Run appropriate firmware/companion tests and release-tool tests; verify unchanged source hashes and private/runtime artifact exclusions. Record results without claiming live-device acceptance.
6. Commit the complete current-only tree locally, then create its annotated immutable tag: git tag -a release-<id> -m '<release title>'. If it already exists, stop and inspect rather than moving it. The current tag must point to main HEAD at publication time.
7. Build and verify everything locally from the repository root:

```sh
python3 tools/releases.py --output /path/outside/checkout/release-assets
```

This checks the registry, verifies/creates local historical branches from their tags, verifies each tag's source tree and builds a ZIP, release notes and SHA256SUMS.txt per numbered bundle. It performs no network writes without --publish. ZIP files contain tracked source only, plus a fresh CHECKSUMS.sha256 for their members. Runtime secrets, environments, caches, symlinks and common token/private-key patterns are rejected. This check is not a proof that arbitrary historical source contains no sensitive literals; inspect source before publishing.

The old source folders may embed historical baseline fixtures or comparison manifests required by their original package. Those are preserved within a release, rather than mistaken for extra top-level releases.

## Publishing, only when authorized

The current migration is on hold. When the user authorizes publication:

```sh
python3 tools/releases.py --output /path/outside/checkout/release-assets --publish
```

Requires Git and authenticated GitHub CLI with repository write access. The script verifies origin, clean main, the current frozen tag and fast-forward ancestry. It pushes main, archive branches and release tags atomically, without force. It creates/refreshes documented GitHub Releases and uploads the source ZIP and SHA256SUMS.txt. Only the registry's current release is marked Latest. Uploaded asset SHA-256 digests are verified against GitHub's response. Existing matching releases can be resumed after a partial failure; their documentation/assets are refreshed deliberately. A failure after the Git push can leave some release pages pending; rerun the same immutable plan to finish.

Never change repository visibility, install firmware or publish a new version simply because tests passed. Honor the user's latest publishing instruction. After successful publication, verify remote main/tag SHAs, archive refs, release assets/digests and Latest status; record the result locally.
