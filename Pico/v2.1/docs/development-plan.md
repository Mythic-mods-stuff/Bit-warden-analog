# Proposed implementation plan

This was the initial staged proposal. The owner subsequently requested local implementation with two changes: Enter after every typing sequence and factory reset formatting the entire SD card. The implementation and remaining hardware checks are described in `current-build.md`. Deployment and actual destructive tests remain pending.

| Milestone | Expected result |
| --- | --- |
| 1: baseline | Frozen rollback bundle, hashes, independent firmware workspace, findings, and test checklist. Hardware reproduction remains pending. |
| 2: input/UI | Separate hardware/input/rendering/screens/application state; normalized detents, debounced press events, predictable Back, selection persistence, timeout handling in every screen. |
| 3: authentication/HID | Central lock handling, masked secret input, sanitized errors, explicit typing approval, automatic Enter after each confirmed sequence, replace unauthenticated lockout reset with an agreed policy. Establish development versus normal-use USB profiles with tested maintenance access. |
| 4: storage | Distinguish empty, incomplete, corrupt, and unsupported vaults; validate schemas/parameters and versions; preserve previous committed data while writing/verifying a new generation; define recovery and migration explicitly. |
| 5: reset | Deliberate unlocked reset, persistent interruption tracking, whole SD filesystem format, verified completion, new setup. |
| 6: workflows | Sorted browsing, edit with Save/Cancel, deliberate delete confirmation, reliable settings, preflighted US/German keyboard mappings. |

## UI proposal

Four LCD rows: title, two scrolling choices, instruction footer. Main choices: Credentials, Add credential, Settings, Lock. Locked choices: Unlock and Device information, with no credential metadata exposed.

Rotation moves selection; short press selects; long press goes Back/cancels. Editors use explicit Done/Delete choices and long press cancels. Credential actions: Type username, Type password, Type both, Edit, Delete, Back. Every typing action requires a separate confirmation and sends to the currently focused host field. Every field sends Enter; combined output sends username, Tab, password, Enter. Validate the entire intended output against the configured layout before sending any keys.

Settings: Auto-lock, Keyboard layout, Device information, Factory reset, Back. Display rendering stays separate from logical screen state so an SH1106 renderer can be added later.

## Storage and reset proposal

Do not automatically initialize when any existing vault artifact suggests an incomplete or damaged vault. Authenticate before accepting decrypted content. Use validated generations with explicit commit/recovery rules, bounds on inputs, and failure messages that do not claim an operation succeeded when verification failed. Neither rename nor flush alone proves SD power-loss durability. Recovery must not silently hide authentication failure by selecting an older valid vault.

Factory reset requires an unlocked session, a warning defaulting to Cancel, explicit Reset selection, button release, then a three-second hold. Before deletion, persist and verify reset intent. Format the complete SPI-connected SD block device, including unrelated files, after persisting reset intent in Pico flash. Verify absence; leave failures/interruption in reset-recovery mode. A damaged reset record must not silently become a new vault. Cancel pending approvals on auto-lock. Any pending Pico reset marker blocks vault access on reboot and requires fresh confirmation before another format.

By owner request, Factory reset now performs a whole SD format. Numbered test files, `PICO_TEST.TXT`, all vault generations, and every unrelated SD file are removed. This supersedes the earlier vault-files-only reset proposal.

No claim of cryptographic erasure is possible with the current PIN-derived key architecture and recoverable SD remnants. A random data key wrapped only by the same short PIN would not eliminate offline guessing. Backups remain outside the device reset's scope.

## Security boundaries and deferred decisions

Remain in CircuitPython for initial reliability work. Do not change the KDF, PIN rules, or file format silently. A proposed six-digit minimum for new dummy vaults needs usability discussion; six random decimal digits have only about 20 bits of entropy. Existing PIN compatibility and migration need explicit decisions. Benchmark KDF latency before choosing parameters. No forgotten-PIN recovery is promised.

Treat writable firmware and REPL access as separate from authenticated application commands. Hiding development interfaces does not establish resistance to physical firmware replacement. C/C++ should be evaluated for maintained cryptography, controlled USB exposure, memory handling, and a future verified boot/debug policy, rather than assumed to make weak PINs secure.

RP2350 security/errata, OTP provisioning, a secure element, recovery keys, and an authenticated versioned companion protocol are future design reviews. No OTP writes, secure-element dependency, wireless feature, bulk-export endpoint, or new hardware purchase is authorized by milestone 1.

Before storage testing, resolve the observed exFAT/read-only host mount and confirm the card actually being tested. Do not fix this by automatically formatting or remounting it.
