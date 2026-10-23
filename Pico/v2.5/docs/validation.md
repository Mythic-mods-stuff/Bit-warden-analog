# Validation, 23 October 2026

- Firmware: 147 unittest cases passed.
- Companion: 100 unittest cases passed, including GTK behavior, authenticated long fields, separate focus acknowledgements, cancellation, private Unix IPC and native-messaging framing.
- Real Firefox 158.0: 8 Selenium DOM tests passed using a separate temporary profile and dummy credentials. Includes the existing website/Login/login.html, ambiguous/hidden/read-only fields, maxlength, changed focus/navigation and text replacement. The production focus logic is injected for these tests; the harness substitutes a window binding for WebDriver's isolated global binding.
- JavaScript background checks passed: active tab/window/URL binding, top-frame routing, malformed operations and cleanup.
- Shell syntax and updater --help checks passed. No firmware or SD data was deployed/changed; no native host was registered in the owner's Firefox profile.

Full physical Pico → companion → native host → installed Firefox add-on → HID acceptance remains pending. Host tests cannot measure Pico heap capacity or guarantee focus between checks. Temporary add-on packaging/installation is documented separately.

Copied-file comparison: copied-files.json. Unchanged files were copied from previous releases; older release folders were preserved.
