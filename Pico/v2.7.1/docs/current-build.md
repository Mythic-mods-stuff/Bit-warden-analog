# Current build: v2.7.1

Optional local Instant typing setting, Off by default. When enabled it skips only the local Send to focused app confirmation for username/password/both actions. The existing Sender, preflight checks and Firefox combined-output restrictions are retained. Companion approval is unchanged. The non-secret preference is verified on save in Pico flash at /vault-typing.json and defaults Off if absent/invalid/unreadable; reset clears it to Off.

Encrypted SD schema, keys/PIN behavior, USB protocol, input timing and boot configuration are unchanged. Companion v0.7 remains compatible. Use this release's own update.sh; the unchanged companion v0.7 wrapper targets v2.7. See README and validation.md. Hardware acceptance of v2.7.1 is pending.
