# Local release preparation — 10 November 2026

**Publication is on hold at the owner's request.** This work has not pushed main, archive branches or tags, and has not created GitHub Releases. The existing remote main commit is 6e15b68c1441f82d843989749167507f18ebd6f6.

## Prepared locally

- 19 numbered release bundles, covering all 16 firmware versions and 11 companion versions, bundled with documented compatible counterparts.
- 18 historical bundle branches/tags and a current release tag on main. One additional archive/legacy branch/tag preserves unnumbered experiments and recovery tools.
- Current-only main source folders: Pico/v2.8 and PC/v0.8. Existing implementation files and embedded baseline fixtures are unchanged.
- Each historical release has root documentation, changelog, provenance, install/compatibility notes and source hashes. Release ZIPs have internal CHECKSUMS.sha256, external SHA256SUMS.txt and release-page notes. Current documentation explains the v2.8 downgrade limit.
- ARCHIVES.md, RELEASES.json and CHANGELOG.md index all releases. RELEASING.md, AGENTS.md and tools/releases.py preserve the workflow for future versions.

## Executed checks

- Current-only layout: **186 firmware tests passed in 34.324 seconds**.
- Current-only layout: **126 companion tests passed in 67.325 seconds**, including GTK interface tests; no skips reported. Existing GTK/PyGObject deprecation warnings were nonfatal.
- Release tooling: **8 tests passed in 0.045 seconds**, covering registry/branch conflicts, package/version boundaries, private/runtime artifact rejection, ZIP/member checksums and dirty-tree publication refusal.
- Byte/mode comparison against the preserved source commit passed for all 19 bundles, totaling **2,325 source-file occurrences** (shared versions intentionally occur in multiple bundles).
- Current root documentation links resolve locally or target documented archive/release URLs. Python syntax/comment checks passed for new tooling; the companion updater --help still resolves to current firmware.

## Local locations and review

The prepared Git checkout is `/home/user/Projects/Bit warden analog-publication`. The original development workspace remains `/home/user/Projects/Bit warden analog`. Built assets are outside Git at `/home/user/Projects/Bit warden analog-release-assets`. Review the registry/index, archive branch trees and ZIP checksums before authorizing publication.

Rebuild and verify locally from the prepared checkout:

```sh
python3 tools/releases.py --output "/home/user/Projects/Bit warden analog-release-assets"
```

Do not append --publish until the user authorizes publication. Historical hardware tests are not newly certified. No real vault was read, firmware installed, browser registration altered or repository visibility changed.
