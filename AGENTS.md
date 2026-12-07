# Project development instructions

- Always create a new version folder for firmware or companion updates. Preserve all earlier releases in frozen tags and documented GitHub Releases. Main contains only the current firmware/companion release folders; original development workspaces may retain earlier folders locally.
- Use `Pico/vX.Y/` for Pico firmware and `PC/vX.Y/` for the desktop app in this GitHub checkout. Current releases are `Pico/v3.0.4/` and `PC/v0.12/`. The original owner workspace uses `vX.Y/` and `companion-app-vX.Y/`; the README shows the current GitHub layout.
- Every companion fix or update creates the next `PC/vX.Y/` version by copying the preceding companion release. Never patch an earlier companion version for a new fix.
- Start each release by copying the previous complete release using filesystem copy operations. Edit only files that actually need changes. Unchanged files must remain byte-identical; do not regenerate or reformat them.
- Preserve the existing release structure, including firmware, bundled libraries, tests, current usage documentation, launchers and update scripts. Exclude machine-local virtual environments, caches, runtime records and secrets from release copies.
- Never write new code comments. Preserve comments already present in copied files. Explain behavior in Markdown documentation.
- Every firmware release must include an executable `update.sh` that supports `--dry-run` and `--target`, verifies the maintenance-mode target, copies only changed/new firmware and verifies installed bytes. Preserve PIN, SD contents, pairing and preferences; never mirror/delete the device filesystem or overwrite device `settings.toml` during ordinary updates.
- Every companion release must include executable `run.sh` and `update.sh`; its updater must forward to the corresponding firmware release. Use relative release paths, not a hard-coded checkout location.
- Do not automatically deploy firmware, reset/format storage, change browser registrations or publish/push releases unless the user authorizes that action. Building an update package does not imply installing it on hardware.
- Keep release READMEs, current-build notes and the root changelog accurate. Document setup, update commands, pairing, recovery from common connection errors, compatibility and outstanding hardware checks.
- Run relevant firmware and companion tests, including GTK tests when available. Use dummy data and temporary directories. Never read real vault contents or print PINs, credentials or pairing keys for diagnosis.
- Record exact validation and remaining hardware checks in useful release documentation. Verify SHA-256 copies against the previous source; keep detailed administrative comparison reports locally instead of duplicating them across downloads.
- Review existing Git changes without discarding or staging unrelated work. Local workspace paths differ from the organized GitHub `Pico/` and `PC/` layout; preserve local paths and existing Firefox host registrations.
- For system/desktop configuration, follow the applicable Omarchy skill. Diagnose permissions before changing them; never run the companion as root or grant world-writable serial access.

## Required release lifecycle

- Follow RELEASING.md on every future version. Main contains only the current firmware/companion folders. Bundle documented compatible counterparts. Preserve EVERY numbered previous version in a release and immutable tag; do not create archive branches.
- Before removing old version directories from main, verify their release tags preserve their source. Never move published tags or force-push release history. Unnumbered legacy tools remain preserved by archive-legacy-20261110.
- Keep README.md, CHANGELOG.md, RELEASING.md, .github/releases.json and useful release documentation accurate. Remove duplicate administrative reports/historical baseline copies from current packages. Keep required source, libraries, tests, setup, update and recovery instructions.
- Every release must offer separate, clearly named Firmware-vX.zip and Companion-vY.zip assets where applicable, direct download links and start guides. Preserve executable scripts and bundled libraries. Keep GitHub's complete source archives, but do not upload duplicate whole-repository ZIPs or administrative checksum files. A packaging refresh uses a new -source-rN tag and previous_tag; implementation version numbers stay unchanged if source behavior is unchanged.
- Run python3 tools/releases.py --output /path/outside/checkout for local checks and notes. --publish must honor the user's latest authorization. This checkout targets Mythic-mods-stuff/Bit-warden-analog; publish only within the user’s current authorization.
- Do not invent original release dates or claim historical hardware validation. A download/repository cleanup never implies installing firmware or changing browser registration.

## README source counts

- Always keep the root README's Lines of code table current for every change/release. Stage new tracked source files, run python3 tools/source_counts.py --write, then commit README.md with the change. Use --check before publication.
- Count all current project parts separately: firmware, companion, Firefox extension/native helper, setup/update scripts, tests and release tooling/CI. Physical counts include comments and blank lines; exclude documentation/manifests, vendored libraries, binary .mpy files, environments/caches and archived versions.
- The pinned GitHub Actions workflow refreshes only README.md on main, checks pull requests without write credentials, and never changes release tags or device files. Preserve this automation in future updates.
