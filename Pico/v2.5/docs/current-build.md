# Current build: v2.4

See the release README, docs/v2.4.md and companion v0.4 PROTOCOL.md for the current feature/security specification. Earlier copied documents are historical.

The paired companion can list account names/usernames while unlocked, select entries for update/deletion, and request delayed HID. Every write/delete/type requires fresh physical approval. No stored-password download, remote unlock or bulk export is added. The app has Credentials, Add/Edit and Settings pages.

The existing boot, cipher/storage format, PIN behavior, local UI, input/HID driver and full-card reset remain compatible. USB is unencrypted and trusted local connection assumptions remain. Physical RP2040 heap, USB/LCD and focus/layout testing is still required.
