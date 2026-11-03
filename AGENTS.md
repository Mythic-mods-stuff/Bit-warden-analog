# Project development instructions

- Always create a new version folder for firmware or companion updates. Preserve all earlier release folders.
- Use `Pico/vX.Y/` for Pico firmware and `PC/vX.Y/` for the desktop app in this GitHub checkout. Current releases are `Pico/v2.7.2/` and `PC/v0.7/`. The original owner workspace uses `vX.Y/` and `companion-app-vX.Y/`; directory-map.json maps those paths.
- Start each release by copying the previous complete release using filesystem copy operations. Edit only files that actually need changes. Unchanged files must remain byte-identical; do not regenerate or reformat them.
- Preserve the existing release structure, including firmware, bundled libraries, tests, documentation, launchers and update scripts. Exclude machine-local virtual environments, caches, runtime records and secrets from release copies.
- Never write new code comments. Preserve comments already present in copied files. Explain behavior in Markdown documentation.
- Every firmware release must include an executable `update.sh` that supports `--dry-run` and `--target`, verifies the maintenance-mode target, copies only changed/new firmware and verifies installed bytes. Preserve PIN, SD contents, pairing and preferences; never mirror/delete the device filesystem or overwrite device `settings.toml` during ordinary updates.
- Every companion release must include executable `run.sh` and `update.sh`; its updater must forward to the corresponding firmware release. Use relative release paths, not a hard-coded checkout location.
- Do not automatically deploy firmware, reset/format storage, change browser registrations or publish/push releases unless the user authorizes that action. Building an update package does not imply installing it on hardware.
- Keep release READMEs, current-build notes and root `PROJECT_STATUS.md` accurate. Document setup, update commands, pairing, recovery from common connection errors, compatibility and outstanding hardware checks.
- Run relevant firmware and companion tests, including GTK tests when available. Use dummy data and temporary directories. Never read real vault contents or print PINs, credentials or pairing keys for diagnosis.
- Record exact validation results and remaining hardware acceptance checks. Generate SHA-256 copy comparisons against the previous release, distinguishing copied, changed, added and intentionally excluded files.
- Review existing Git changes without discarding or staging unrelated work. Local workspace paths differ from the organized GitHub `Pico/` and `PC/` layout; preserve local paths and existing Firefox host registrations.
- For system/desktop configuration, follow the applicable Omarchy skill. Diagnose permissions before changing them; never run the companion as root or grant world-writable serial access.
