"""Hold encoder button while connecting USB to enter maintenance mode."""
import board
import digitalio
import storage
import time
import usb_cdc
import usb_hid

switch = digitalio.DigitalInOut(board.GP4)
switch.switch_to_input(pull=digitalio.Pull.UP)
time.sleep(0.05)
maintenance = not switch.value
switch.deinit()

usb_hid.enable((usb_hid.Device.KEYBOARD,))
usb_cdc.enable(console=maintenance, data=False)
if not maintenance:
    storage.disable_usb_drive()
    storage.remount("/", readonly=False)
# Maintenance leaves CIRCUITPY host-writable; the application disables the vault.
