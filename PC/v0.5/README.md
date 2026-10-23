# Pico Vault Companion v0.5

Copied from v0.4.2; older releases remain available. Keeps the sidebar, independent Edit picker, contextual actions and click-again-to-deselect behavior.

New: random generation/editing to 512 characters, compatible long-field transport, and optional Firefox-aware combined typing with firmware v2.5. Site names remain limited to 32 characters. The existing vault-wide storage budget still applies.

## Start and upgrade

```sh
"/home/user/Projects/Bit warden analog/PC/v0.5/run.sh"
```

The launcher prepares a release-local Python environment and requires the same GTK system dependencies as previous versions. Close older instances first. No new hardware is needed. The executable `update.sh` forwards to `../../Pico/v2.5/update.sh`; run it only with the Pico in maintenance. It skips unchanged files and preserves device data. See [firmware installation](../../Pico/v2.5/README.md).

## Firefox-aware combined typing

Follow [Firefox setup](firefox/README.md), then enable **Firefox focus** in the unlocked Pico's Settings. Select a credential, combined typing and an appropriate delay in the app. Physically approve on the Pico and focus the username input before the countdown finishes. The add-on validates that field and chooses the closest suitable password input in the same form, skipping links such as Forgot password. Username is typed first, password second, then Enter. There is no Tab in assisted mode.

Missing helper, ambiguous/unsupported forms or changed focus stop output; they do not silently revert to Tab. Single-field typing is unchanged. Disabling the Pico setting restores username → Tab → password → Enter. With the setting On, standalone combined typing requires the companion/add-on.

Automatic Enter can submit a form. Keep focus in the intended page throughout. Stopping cannot retract partial text or Enter. A focus check is not proof that the host/site is trustworthy, and checks have timing gaps. Only metadata and focus instructions/lengths travel to the Firefox helper; passwords remain HID output after physical approval. The paired computer can of course observe that output.

## Tests

```sh
cd "/home/user/Projects/Bit warden analog/PC/v0.5"
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests
node firefox/tests/test_background.js
```

Optional real Firefox DOM tests use a separate temporary profile and dummy inputs, including your existing Login/login.html:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python firefox/tests/test_firefox_dom.py
```

Selenium may download a matching geckodriver. These tests do not install the add-on in your personal profile or exercise actual Pico HID. See [hardware acceptance](../../Pico/v2.5/docs/v2.5.md).
