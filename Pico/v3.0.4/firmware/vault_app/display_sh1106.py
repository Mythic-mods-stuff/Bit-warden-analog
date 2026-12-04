import displayio
import i2cdisplaybus
import terminalio
from adafruit_display_text.label import Label
from adafruit_displayio_sh1106 import SH1106

from vault_app.display import text_rows


class OLED:
    columns = 21
    rows = 7

    def __init__(self, i2c, address=0x3C):
        displayio.release_displays()
        bus = i2cdisplaybus.I2CDisplayBus(i2c, device_address=address)
        self.display = SH1106(bus, width=128, height=64)
        self.display.auto_refresh = False
        group = displayio.Group()
        self.labels = []
        for row in range(self.rows):
            label = Label(terminalio.FONT, text="", color=0xFFFFFF, x=2, y=4 + row * 8)
            group.append(label)
            self.labels.append(label)
        self.display.root_group = group

    def show(self, lines):
        for label, text in zip(self.labels, text_rows(lines, self.columns, self.rows)):
            label.text = text
        self.display.refresh()
