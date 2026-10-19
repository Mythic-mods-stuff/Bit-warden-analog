# Release workflow

For every new version folder (for example, `v2.01/`), provide an executable
`update.sh` at its root so the owner can upgrade the Pico in maintenance mode.
The updater must copy only changed/new firmware files, verify the result, and
leave SD data and device preferences alone. Do not deploy automatically.

Build each new version by copying the previous version using commands, then
edit only files that need changes. Preserve earlier versions as fallbacks.

Do not add comments to new or changed code. Keep unchanged copied files
byte-identical rather than rewriting them to remove existing comments.
