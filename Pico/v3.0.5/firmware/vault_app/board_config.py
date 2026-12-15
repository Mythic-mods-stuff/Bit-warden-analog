import board
import busio
import digitalio
import os
import rotaryio
import supervisor
from vault_app.display_sh1106 import OLED

# Measure the actual encoder before changing this calibration.
ENCODER_COUNTS_PER_STEP = 1


class Hardware:
    def __init__(self):
        self.i2c = busio.I2C(board.GP1, board.GP0, frequency=100000)
        self.display = OLED(self.i2c)
        self.encoder = rotaryio.IncrementalEncoder(board.GP2, board.GP3)
        self.button = digitalio.DigitalInOut(board.GP4)
        self.button.switch_to_input(pull=digitalio.Pull.UP)
        self.keyboard = None
        self.sd = None
        self.mounted = False
        self.encoder_counts_per_step = ENCODER_COUNTS_PER_STEP

    def connect_sd(self, readonly=False):
        import sdcardio
        import storage
        if self.sd is None:
            self.spi = busio.SPI(clock=board.GP10, MOSI=board.GP11, MISO=board.GP12)
            try:
                self.sd = sdcardio.SDCard(self.spi, board.GP13, baudrate=1000000)
            except Exception:
                self.spi.deinit()
                raise
        if not self.mounted:
            try:
                os.stat("/sd")
            except OSError:
                os.mkdir("/sd")
            self.vfs = storage.VfsFat(self.sd)
            storage.mount(self.vfs, "/sd", readonly=readonly)
            self.mounted = True

    def format_sd(self):
        """Format ONLY the SPI SD block device; never erase CIRCUITPY."""
        import storage
        if self.sd is None:
            raise RuntimeError("NO_SD_DEVICE")
        if self.mounted:
            storage.umount("/sd")
            self.mounted = False
        try:
            os.stat("/sd")
        except OSError:
            os.mkdir("/sd")
        # Invalidate the old partition table/boot sector so mkfs cannot reuse
        # just one old partition and leave another partition accessible.
        blank = bytes(512)
        self.sd.writeblocks(0, blank)
        checked = bytearray(512)
        self.sd.readblocks(0, checked)
        if checked != blank:
            raise OSError("PARTITION_RESET_VERIFY")
        storage.VfsFat.mkfs(self.sd)
        self.vfs = storage.VfsFat(self.sd)
        storage.mount(self.vfs, "/sd")
        self.mounted = True

    def usb_connected(self):
        return supervisor.runtime.usb_connected

    def connect_keyboard(self):
        import usb_hid
        from adafruit_hid.keyboard import Keyboard
        self.keyboard = Keyboard(usb_hid.devices)
        return self.keyboard
