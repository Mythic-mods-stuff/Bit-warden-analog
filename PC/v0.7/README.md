# Pico Vault Companion v0.7

Copied from v0.6 with connection setup and pairing guidance improvements. Earlier releases are preserved; unchanged application, browser, protocol mechanics and library files are copied byte-for-byte.

- Serial access errors distinguish missing uucp membership from membership that is not active in the current login session. They explain the complete desktop logout and point to setup instructions rather than suggesting re-pairing.
- Pairing guidance explains initial Reject selection, turning to Approve, short clicks and hold-to-reject. Closed windows, physical rejection and cancellation have distinct instructions.
- New-PC guidance explains forgetting the previous paired computer without resetting the vault. Pairing persistence failures still identify Pico storage; existing local/USB error separation and uncertain-outcome handling remain.
- `check-setup.sh` reports dependencies, effective/configured group membership and serial access without opening ports, changing permissions or reading secrets.

## Start and update

Close older app instances. From this directory:

```sh
./check-setup.sh
./run.sh
```

The launcher creates a fresh local virtual environment and installs pyserial when necessary. GTK4/PyGObject are OS dependencies. Follow [setup.md](docs/setup.md) for explicit prerequisite, permission, pairing, update and troubleshooting instructions.

`./update.sh --dry-run` and `./update.sh` forward to `../../Pico/v2.7/update.sh`. Enter Pico maintenance mode first. Vault contents, PIN, pairing and preferences are preserved. Starting this app does not install firmware. It supports the same protocol/capabilities as v0.6; firmware v2.7 adds the improved LCD rejection notice.

Existing Firefox helpers remain compatible; keep the registered directory and reload a temporary extension after Firefox restarts. Do not rerun the host installer for this release. For a new installation use the copied `firefox/README.md` instructions with paths adjusted to this release. The extension/native host themselves are unchanged.

See [validation](../../Pico/v2.7/docs/validation.md) and [copy comparison](changes-from-v0.6.json). No credentials, pairing records, virtual environments or caches are packaged as release source. No automatic privilege changes, pairing retries or firmware deployment are introduced.
