# Protocol 2 — v2.9 / v0.9

Local USB CDC data protocol. Credential operations require a paired, unlocked Pico; the v2.9 restore flow also permits a paired locked/new vault with physical approval and on-device backup PIN. Maintenance disables this API and retains file/console access. Existing HMAC framing, pairing persistence and cipher/storage format are unchanged. Normal mode has HID plus CDC data, no REPL or exported drives. Matching releases are required for the new features. The preceding capability set remains accepted for basic companion operations.

Requests are ASCII JSON plus LF, maximum 12288 bytes excluding LF. Firmware reads/writes at most 64 bytes per poll and handles at most ten complete frames per second. Host replies are bounded to 8192 bytes, enlarged from 1024 for one maximum-length Unicode metadata entry. Catalogue replies are one entry each, never a password dump. Unknown fields, invalid types, out-of-range values and extra response fields fail closed. Fixed errors do not echo payloads or raw exceptions.

## Existing envelope

Public requests have exactly protocol:2, integer id:1..2147483647 and type:hello|status. Hello returns device pico-vault, firmware version, normal mode, a fresh 32-byte hex challenge, and capabilities:

```
["status", "pair", "save", "update", "layout", "save-progress", "catalog", "manage", "hid-delay", "long-fields", "firefox-focus"]
```

Public status returns only locked/unlocked. It exposes no metadata/counts. Status retains the v0.3.1 fix: at most one outstanding request is resumed across read deadlines, preserving ID and partial data without writing another request, resetting hello or reopening the port. Queued commands cannot overtake it. Explicit disconnect and real I/O/protocol failures still terminate the connection.

An authenticated outer request has exactly protocol, id, type:"auth", client (32 lowercase hex), counter (strictly increasing integer 1..2147483647), body (ASCII JSON string, max 8192 characters), mac (64 lowercase hex). The 32-byte pairing key K is looked up by client. With raw challenge C, counter N, request ID I and exact body bytes B:

```
HMAC-SHA256(K, ASCII("pico-vault-request-v2") || 0x00 || C || uint32be(N) || uint32be(I) || ASCII(B))
```

Signed responses use the same construction with pico-vault-response-v2 and the exact response-body string. The host verifies the MAC before schema/result validation. A valid request MAC consumes the counter before operation validation. Client keys are issued only through the existing physically initiated/approved pairing window and compared code workflow, over trusted USB. This is not encrypted transport or authenticated DH. Hello/reset/disconnect invalidates the old session and cancels pending work.

Every decoded request body contains exact op and operation (random 32 lowercase hex) fields, plus only the fields listed for that operation. Signed errors are exactly ok:false,error:<fixed code>. No credential-read/export, remote unlock or lockout-reset operation exists. Authenticated remote lock is described below.

## Metadata catalogue

All catalogue requests require pairing authentication and unlocked state.

- catalog_start: no additional fields. Result exactly ok:true,state:"catalog",catalog:<fresh 32 hex>,count:0..24. Creates a new list of opaque per-entry tokens, bound internally to the current storage generation.
- catalog_get: additional catalog and index (integer 0..count-1). Result exactly ok:true,state:"entry",catalog,index,target:<32 hex>,site:<lowercase hex UTF-8>,username:<lowercase hex UTF-8>. No password or encrypted credential blob is returned.

One entry per reply bounds memory/serial framing. The host decodes UTF-8 and validates site length <=32, username length <=512, no control characters and a nonblank site. Exact schemas reject any extra field, including password, even with a valid MAC. The firmware does not mutate credentials or refresh inactivity timers when listing. The host publishes a complete list after fetching all pages; if lock/error interrupts it, no partial list is published. Metadata is held in memory, never deliberately cached in local files.

A new catalogue, lock, hello/disconnect, or changed vault generation invalidates old references. The app automatically loads after unlock when paired and reloads after its own writes; local Pico changes require Refresh entries if a stale selection is reported. Metadata already disclosed to a host cannot be revoked or reliably zeroized. The UI clears its list/search/private fields when it observes locked/unknown/disconnected status.

## Selected-entry actions

Additional fields:

- entry_update: catalog,target,changes. Changes contains exactly one or both username/password; omitted fields remain unchanged. A checked blank username may clear it. Empty changes, a blank replacement password, extra keys/site changes, layout mismatch or duplicate site/username are rejected.
- entry_delete: catalog,target. Deletes exactly the chosen index via the existing verified encrypted snapshot writer.
- entry_type: catalog,target,mode:"username"|"password"|"both",delay:integer 0..30. Preflights complete HID output on the Pico, including keyboard layout and nonempty chosen fields. Every mode includes Enter; both includes Tab between fields.

Results initially are exactly ok:true,state:"pending". Targets resolve under the active list/generation, then bind the pending action to the selected index and generation. Validation repeats before executing. The app does not need to open the legacy physical update window. An active editor/pairing/reset/other pending action returns Busy. Normal browse screens and benign return-to-main notifications permit requests. Non-ASCII site names are rejected for actions so the complete target is reviewable on the current LCD; metadata listing still permits them.

All actions display a fresh physical approval, default Reject. Info pages show the complete username (ASCII escapes for non-ASCII), and typing delay; OK approves, long press rejects. Button release/idle is required before arming. Input from a prior press cannot authorize an action. No incoming request automatically approves itself.

entry_poll and entry_cancel add no fields. They address the same operation ID; they cannot select a new target. Exact normal result: ok:true,state:<pending|saving|saved|rejected|cancelled|uncertain|typing|typed>. A countdown poll instead has exactly ok:true,state:"countdown",remaining:integer 0..30. Repeated begin requests for the retained same operation report its state without replacing values, deleting another entry or typing again. A changed request type/token/catalog for that operation fails.

Approvals expire after 60 seconds, or earlier on lock/connection loss. Writes move to saving after approval, then wait for an authenticated saving reply to be written to CDC before the blocking verified save. Saved means successful encrypted write/read-back/authenticate/decrypt/compare; it does not mean forensic erasure of prior snapshots. A late cancel preserves a completed saved result. A failed write locks the vault and leaves an uncertain outcome under the existing storage-recovery rules.

## HID countdown and cancellation

Typing moves to countdown only after physical approval. The timer starts then, independent of host polling, and is bounded to 30 seconds. The pending operation is retained for 180 seconds after approval. Before the due time the Pico sends no HID report. At the due time it revalidates selection/generation, connects the keyboard and starts the existing incremental Sender. Completion is typed; no credential text is returned to the app. The host's progress updates never present/activate the window.

Encoder movement/click, authenticated entry_cancel, observed USB/CDC disconnection, inactivity lock or expiry cancels pending output and releases keyboard state. Cancellation before any start is cancelled; after typing began it is conservatively uncertain because partial input/Enter cannot be retracted. Automatic lock runs before countdown/typing processing and is never extended by remote requests. A delay at or beyond auto-lock can therefore be cancelled instead of typing. At delay 0 output may begin immediately after approval. HID goes to the host's current keyboard focus; typed is not proof of the intended field or a successful login.

No type/write/delete request is automatically retried after timeouts or reconnection. Before submission the host persists its existing mode-0600 CHECK_PICO marker in its mode-0700 pairing directory. Known saved/typed/rejected/cancelled responses clear it. Ambiguous errors preserve it across app restarts and block another action until the owner inspects the Pico/focused application and acknowledges locally. The marker contains no account metadata, passwords or requests. Deleting host configuration or using an older app can bypass this workflow reminder; physical approvals and generation checks remain the device boundary.

## Retained behavior and limits

save_begin/save_poll/save_cancel (adding), layout, the legacy update_prepare/update_begin/update_poll/update_cancel, and physically initiated pairing remain supported with their prior exact schemas. The earlier cipher, key/PIN architecture, 4000-iteration KDF and alternate encrypted snapshots are unchanged. Pairing keys remain extractable/readable in maintenance; immutable hardware protection, cryptographic memory erasure and resistance to offline PIN guessing are not established.

The paired host may now read all account names/usernames while unlocked. It never receives stored passwords through the CDC API; HID typing deliberately delivers them to the focused application. A compromised host can retain metadata, observe typed/new/generated values and request actions, each requiring physical approval. HMAC provides integrity/authentication, not confidentiality; both pairing material and credential submissions traverse USB without transport encryption. Use a trusted direct USB connection.

The optional host preference stores only typing_delay (0..30, default 5). Pairing records, CHECK_PICO and that preference are the only deliberately persisted desktop state; no catalogue or password cache is written. Refer to the preserved v0.3 documentation for pairing/storage details and the firmware acceptance checklist for actual RP2040 heap/USB/LCD/keyboard testing.


## v2.5 assisted focus

Username/password inputs and generated values are bounded to 512 characters. Site remains 32. The encrypted format and total 8192-byte plaintext budget are unchanged. The request limit includes JSON escaping of the authenticated body.

Only the locally configured Pico Firefox preference enables assisted combined typing. It cannot be toggled through the protocol. Physical approval and countdown still apply. Singles and setting-Off combined output keep their previous behavior.

An authenticated entry_poll may return exactly ok:true,state:"focus",phase:"username"|"password",ticket:<fresh 32 lowercase hex>,username_length:1..512,password_length:1..512. No field values are included. The app uses the private Firefox helper to validate/focus the relevant field, then sends entry_focus with operation, ticket and phase. Each focus ticket is short-lived, bound to that operation and phase, and consumed once. Invalid, expired or replayed acknowledgements cannot authorize the next field.

Username confirmation releases username HID without Enter/Tab. On completion a separate password focus ticket is required; its confirmation releases password followed by Enter. No Tab fallback exists. Cancellation before output is definite; after output starts it can be uncertain. Lock/disconnect, local cancellation and focus timeout cancel output. The app checks browser focus during typing, but these are best-effort host assertions with timing gaps, not a protected host boundary.

The approval-to-operation lease is 180 seconds and desktop operation deadline 240 seconds to accommodate long output; normal auto-lock still takes precedence. New hello capabilities require matching releases. No credential-read/export operation has been added.


## v2.6 diagnostic extension

No framing/schema/version change or new capability is required. Existing protocol-2 capability-compatible v2.5 releases remain accepted. Firmware may return the existing signed error shape with LOW_MEMORY or IO_FAILED; the companion maps them to fixed explanatory text. Unknown internal exceptions remain ACTION_FAILED. No raw exception text or credential content is included. IO_FAILED identifies an I/O failure, not specifically SD failure. Local PC marker/pairing-file errors never authorize bypassing outcome checks or automatic action retries.

## v0.7 / firmware v2.7 guidance release

No wire format, capability, framing, cryptography or approval-policy change. Host errors distinguish inactive login groups and provide pairing retry/new-PC instructions. Firmware changes only the pairing rejection notice/return screen and version information. Default Reject and hold-to-reject remain enforced. Setup checks are local and read-only. See docs/setup.md for deployment and permission instructions.

## v2.8 extensions

Hello appends exactly `entry-options`, `remote-lock` to the preceding capability list. Companion v0.8 accepts either complete list and rejects unknown/incomplete sets. Firmware advertises these for v2.8. Envelope HMAC, counters, USB transport and pairing are unchanged.

With entry-options, encrypted entries may additionally contain `folder` (printable ASCII, 0–20 characters, no outer spaces), `favourite` (strict boolean), and `sequence` (list of 1–12 tokens from username/password/tab/enter, including a credential token). Old entries keep their original fields. Authenticated unlocked catalog_get returns these options with defaults: empty folder, false favourite, and username/tab/password/enter when username exists, otherwise password/enter. No password is returned. Metadata is not cached to disk by the companion.

Existing save/update paths accept these optional fields. An update may change metadata without supplying username/password. All existing review, target-generation binding, physical approval and verified persistence checks apply. Unknown fields/types are rejected. Metadata uses the existing 8,192-byte encrypted payload budget; max 24 entries. Earlier firmware parsers reject extended entries.

Typing accepts mode `custom`, resolving saved/default steps on the Pico. The entire plan is validated before output: referenced fields must be nonempty, all characters supported by the selected layout, at most 4,096 HID reports. Only explicit steps run; there is no implicit trailing Enter. Firefox focus On rejects custom mode with SEQUENCE_FOCUS before approval. Existing modes/Firefox flow remain unchanged. Fixed errors additionally include ENTRY_OPTIONS, SEQUENCE_TOO_LONG and SEQUENCE_FOCUS.

Authenticated lock body has exactly `{"op":"lock","operation":"<32 lowercase hex>"}`. It requires a paired valid HMAC/counter but neither unlocked state nor physical approval. On success its signed result is exactly `{"ok":true,"state":"locked"}`. It clears the session, active/pending HID and management state and is idempotent. It cannot undo completed writes or emitted keystrokes. The companion prioritizes a lock event over its pending polling/queued actions, closes its focus bridge and clears catalogue/drafts; uncertain outcomes remain marked for manual checking, never automatic retry. Unlock remains a local PIN operation.

## v2.9 extensions

Hello adds backup-restore, typing-profiles, sequence-waits to the complete v2.8 list. Companion v0.9 accepts the known complete older lists and the new complete list, rejecting unknown combinations. HMAC framing, challenge/counter rules and pairing are unchanged. No remote PIN operation exists.

Entry metadata additionally permits typing_layout (default/US/DE), typing_delay (null for inherited, or strict integer 0–30), shift_tab sequence tokens and {"wait":N} steps. Steps remain 1–12 including a credential field; waits are strict integers 1–30 with at most 60 seconds total. Complete character/output preflight remains and custom sequences require Firefox focus Off. Catalogue adds typing_layout/typing_delay only with the new capabilities. All entry changes keep existing target/generation binding and physical review.

Authenticated backup_begin and backup_poll take only op/operation. backup_begin requires unlocked main/approved-return state and physical approval. backup_poll then returns ready,size. backup_get additionally takes offset and returns chunk,offset,data,size, with at most 384 ASCII characters per chunk. Export is the existing authenticated ciphertext snapshot, verified on the Pico; keys, PIN and plaintext are not returned.

Authenticated restore_begin additionally takes strict integer size:1..24576. restore_chunk takes offset,data, with sequential offsets and 1–384 ASCII characters bounded by declared size. restore_commit validates exact current version-2 header/4,000-iteration format, then requests physical REPLACE approval and on-device backup PIN. No SD replacement occurs until the backup authenticates/decrypts and validates. restore_poll reports pending/pin/saved/rejected/cancelled/uncertain. A restore may start on a paired locked/new vault, preserving device pairing/hardware preferences. Replacement stages ciphertext plus intent and verifies both new active slots. Unfinished replacement requires explicit PIN-based recovery.

transfer_cancel takes op/operation and clears in-memory transfer data/PIN prompts. It preserves terminal saved/uncertain outcomes rather than falsely claiming a completed restore was cancelled. Transfers expire after a bounded interval, reset with new hello, and are cancelled on lock/USB loss. Requests are never retried automatically. Host restore marks an uncertain outcome before restore_commit, retains it on lost replies and clears only confirmed saved/rejected/cancelled states. Longer restore replies allow on-Pico key derivation and verified writes; stopping/disconnecting never resends the request.

BACKUP_INVALID is a fixed error without payload/exception details. Ciphertext is unencrypted transport data, authenticated using the existing pairing HMAC; its vault encryption is separate. The host validates file structure/size only. Backup integrity/password validation is the Pico's job. Auto-lock, PIN-attempt throttling and layout/USB checks remain active.
