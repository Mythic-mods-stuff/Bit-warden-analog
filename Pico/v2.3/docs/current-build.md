# Current build: v2.3

See [release README](../README.md), [hardware acceptance](v2.3.md) and [companion protocol](../../../PC/v0.3/PROTOCOL.md).

New features: physically selected credential updates from companion v0.3, explicit field changes, a layout query for local desktop generation, authenticated save progress and a desktop reminder for uncertain saves. No credential-read, export or remote unlock/typing is added. Every write requires physical approval.

The existing vault format, crypto, storage, boot profile, pairing record, standalone UI/HID and full-card factory reset remain compatible. USB traffic remains unencrypted; trusted direct USB and the existing experimental threat boundaries still apply. Earlier copied documents describe historical builds and may omit the new API.
