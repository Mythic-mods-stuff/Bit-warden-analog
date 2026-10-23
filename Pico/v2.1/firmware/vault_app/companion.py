import json

PROTOCOL_VERSION = 1
MAX_LINE = 256


class StatusProtocol:
    def __init__(self, port, firmware):
        self.port = port
        self.firmware = firmware
        self.rx = b""
        self.tx = b""
        self.discarding = False
        self.next_read = 0
        if port is not None:
            port.timeout = 0
            port.write_timeout = 0

    @classmethod
    def for_usb(cls, firmware):
        try:
            import usb_cdc
            return cls(usb_cdc.data, firmware)
        except Exception:
            return cls(None, firmware)

    def reset_buffers(self):
        self.rx = b""
        self.tx = b""
        self.discarding = False

    def reply(self, request_id, **fields):
        response = {"protocol": PROTOCOL_VERSION, "id": request_id}
        response.update(fields)
        self.tx = json.dumps(response).encode("ascii") + b"\n"

    def handle(self, raw, unlocked):
        request_id = None
        try:
            request = json.loads(raw.decode("ascii"))
            if not isinstance(request, dict) or set(request) != {"protocol", "id", "type"}:
                raise ValueError()
            if type(request["id"]) is not int or not 1 <= request["id"] <= 2147483647:
                raise ValueError()
            request_id = request["id"]
            if not isinstance(request["type"], str):
                raise ValueError()
            if type(request["protocol"]) is not int or request["protocol"] != PROTOCOL_VERSION:
                self.reply(request_id, ok=False, error="UNSUPPORTED_PROTOCOL")
            elif request["type"] == "hello":
                self.reply(request_id, ok=True, device="pico-vault", firmware=self.firmware,
                           mode="normal", capabilities=["status"])
            elif request["type"] == "status":
                self.reply(request_id, ok=True, vault="unlocked" if unlocked else "locked")
            else:
                self.reply(request_id, ok=False, error="UNSUPPORTED_REQUEST")
        except Exception:
            self.reply(request_id, ok=False, error="BAD_REQUEST")

    def poll(self, now, unlocked):
        if self.port is None:
            return
        try:
            if not self.port.connected:
                self.reset_buffers()
                return
            if self.tx:
                written = self.port.write(self.tx[:64])
                if written:
                    self.tx = self.tx[written:]
                return
            if now < self.next_read:
                return
            if b"\n" not in self.rx:
                count = min(self.port.in_waiting, 64)
                if count:
                    self.rx += self.port.read(count) or b""
            if self.discarding:
                if b"\n" in self.rx:
                    self.rx = self.rx.split(b"\n", 1)[1]
                    self.discarding = False
                else:
                    self.rx = b""
                return
            if b"\n" in self.rx:
                raw, self.rx = self.rx.split(b"\n", 1)
                self.next_read = now + 0.1
                if len(raw) > MAX_LINE:
                    self.reply(None, ok=False, error="REQUEST_TOO_LARGE")
                else:
                    self.handle(raw, unlocked)
            elif len(self.rx) > MAX_LINE:
                self.rx = b""
                self.discarding = True
                self.next_read = now + 0.1
                self.reply(None, ok=False, error="REQUEST_TOO_LARGE")
        except Exception:
            self.reset_buffers()
