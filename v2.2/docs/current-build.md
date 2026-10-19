# Current build: v2.2

The current specification and install steps are in [the release README](../README.md). Pairing and save protocol details are in [companion v0.2](../../companion-app-v0.2/PROTOCOL.md). See [hardware acceptance](v2.2.md) before declaring the build verified on a Pico.

The saved vault format, PIN behavior, storage integrity checks, full-card factory reset, input handling, layout-specific random generation and HID output are inherited from v2.1. The new companion API adds authenticated submission of a single entry and physical approval, with no vault-read or remote-unlock capability. Factory reset also removes pairing records. USB transport remains unencrypted and requires a trusted direct connection.

Earlier documents copied into this release describe historical versions. In particular their statements that no companion API exists do not describe v2.2.
