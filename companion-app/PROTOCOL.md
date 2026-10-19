# Pico Vault status protocol 1

Transport: newline-delimited ASCII JSON on the normal-mode `usb_cdc.data` interface. Host opens at 115200, never 1200; CDC console is a separate maintenance interface. The device reads non-blocking chunks and does not update its inactivity timer because of requests.

Requests have exactly `protocol`, `id`, and `type`. Version is integer 1. IDs are integers 1–2147483647; booleans are rejected. Only `hello` and `status` are supported. Device request limit is 256 bytes before newline. Host response limit is 512 bytes. Device processing is bounded to one request per 100 ms, with bounded read/write chunks and partial-write support.

```json
{"protocol":1,"id":1,"type":"hello"}
```

```json
{"protocol":1,"id":1,"ok":true,"device":"pico-vault","firmware":"2.1","mode":"normal","capabilities":["status"]}
```

```json
{"protocol":1,"id":2,"type":"status"}
```

```json
{"protocol":1,"id":2,"ok":true,"vault":"locked"}
```

`vault` is only `locked` or `unlocked`. No screen names, account names/counts, usernames, passwords, PIN information, failure counters, keys, or filesystem paths are returned. The host validates an exact response schema, bounded printable firmware version, expected device marker, version and request ID. Stale response IDs are ignored. Malformed/unexpected content is never echoed into the GUI or logs.

Error replies contain `protocol`, validated `id` or null, `ok:false`, and one fixed code: BAD_REQUEST, UNSUPPORTED_PROTOCOL, UNSUPPORTED_REQUEST, REQUEST_TOO_LARGE. Input text is not reflected. Overlong frames are discarded through newline before resynchronization. Host cancellation, timeout, or malformed responses do not invoke vault operations.

Hello establishes compatibility, not cryptographic authentication. Public status is available to a host that can open the data interface. No pairing or secrets are transmitted in v0.1. Future secret-bearing requests require a separate review of pairing, authentication, permissions, per-request physical approval, and replay protection. There is intentionally no generic command dispatcher, raw REPL, reset-lockout command, unlock command, save endpoint, or bulk export endpoint on this interface.

References: [CircuitPython CDC interfaces](https://docs.circuitpython.org/en/10.2.x/shared-bindings/usb_cdc/index.html), [pyserial API](https://pyserial.readthedocs.io/en/latest/pyserial_api.html), [GTK threading](https://pygobject.gnome.org/guide/threading.html).
