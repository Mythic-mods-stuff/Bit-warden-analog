"""Stable-level debounce; a long press never produces a release click."""


class Input:
    def __init__(self, encoder, button, now, counts_per_step=1):
        self.encoder = encoder
        self.button = button
        self.counts = counts_per_step
        self.position = encoder.position
        self.remainder = 0
        self.raw = not button.value
        self.pressed = self.raw
        self.changed = now
        self.down_at = None  # A button held at boot cannot authorize anything.
        self.long_sent = self.raw

    def reset(self):
        self.position = self.encoder.position
        self.remainder = 0

    def poll(self, now):
        raw = not self.button.value
        if raw != self.raw:
            self.raw = raw
            self.changed = now
        event = None
        if raw != self.pressed and now - self.changed >= 0.05:
            self.pressed = raw
            if raw:
                self.down_at = now
                self.long_sent = False
            else:
                if self.down_at is not None and not self.long_sent:
                    event = "click"
                self.down_at = None
        if self.pressed and raw and self.down_at is not None:
            if not self.long_sent and now - self.down_at >= 0.8:
                self.long_sent = True
                event = "hold"
        position = self.encoder.position
        self.remainder += position - self.position
        self.position = position
        steps = int(self.remainder / self.counts)
        self.remainder -= steps * self.counts
        return steps, event

    def held_seconds(self, now):
        if self.pressed and self.raw and self.down_at is not None:
            return now - self.down_at
        return 0
