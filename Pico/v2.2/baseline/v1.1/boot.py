# Enable a separate USB CDC data port for the v1 PC recovery utility.
# This should preserve the board's default HID devices.
import usb_cdc
usb_cdc.enable(console=True, data=True)
