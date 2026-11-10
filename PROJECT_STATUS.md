# Project status

Current firmware: v2.8. Current companion: v0.8. Features: per-entry custom typing sequences, folders/favourites, non-PIN cursor editing and authenticated remote lock. Unlock remains on the Pico. Existing hardware is the RP2040 Pico, 20×4 LCD, encoder and SPI SD module; OLED/Pico 2 support remains future work.

Main now contains only Pico/v2.8 and PC/v0.8 as top-level release directories. Earlier numbered releases are preserved in separate archive branches/tags; ARCHIVES.md and RELEASES.json list the bundles. Unnumbered tools are preserved separately. Historical validation and source provenance remain with each release.

The v2.8/v0.8 implementation previously passed 186 firmware tests and 126 companion tests including GTK. Physical acceptance remains outstanding. New metadata snapshots are incompatible with older firmware parsers. No firmware has been flashed by this repository reorganization.

This archive/release migration is prepared locally. At the owner's latest instruction, do not push branches/tags or create GitHub Releases until further authorization. See RELEASING.md for the staged process and PUBLICATION.md for checks.
