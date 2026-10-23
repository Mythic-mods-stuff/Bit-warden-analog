"""Proven PCF8574 nibble protocol with cached four-row rendering."""
import time


class LCD:
    def __init__(self, i2c):
        self.i2c = i2c
        self.lines = [None] * 4
        time.sleep(0.05)
        for delay in (0.005, 0.005, 0.001):
            self.nibble(0x30)
            time.sleep(delay)
        self.nibble(0x20)
        time.sleep(0.001)
        for command in (0x28, 0x08, 0x01, 0x06, 0x0C):
            self.command(command)
            if command == 0x01:
                time.sleep(0.002)

    def write(self, value):
        deadline = time.monotonic() + 0.2
        while not self.i2c.try_lock():
            if time.monotonic() >= deadline:
                raise RuntimeError("LCD_BUS")
        try:
            self.i2c.writeto(0x27, bytes((value,)))
        finally:
            self.i2c.unlock()

    def nibble(self, value):
        value |= 0x08
        self.write(value)
        self.write(value | 0x04)
        time.sleep(0.000001)
        self.write(value & ~0x04)
        time.sleep(0.00005)

    def command(self, value):
        self.nibble(value & 0xF0)
        self.nibble((value << 4) & 0xF0)

    def character(self, value):
        self.nibble((value & 0xF0) | 1)
        self.nibble(((value << 4) & 0xF0) | 1)

    def show(self, lines):
        addresses = (0x00, 0x40, 0x14, 0x54)
        for row in range(4):
            text = lines[row] if row < len(lines) else ""
            text = "".join(c if 32 <= ord(c) < 127 else "?" for c in text)[:20]
            text += " " * (20 - len(text))
            if text != self.lines[row]:
                self.command(0x80 | addresses[row])
                for character in text:
                    self.character(ord(character))
                self.lines[row] = text
