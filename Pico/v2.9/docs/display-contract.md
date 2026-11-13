# Display boundary for the future OLED

App.frame(now) produces logical screen rows without writing the bus. App.render(now) sends those rows to hw.display.show(rows). Editor.lines(width=...) uses the driver's advertised character columns for its field preview; the current LCD advertises columns=20 and rows=4. Other screens retain the current four-row menu layout.

The hardware-free display.text_rows() function clips/pads rows and substitutes unsupported LCD characters. The PCF8574 LCD driver owns I2C initialization, cursor addresses and cached writes. It does not own menus, credentials, PINs or approval decisions. Changing the driver must preserve this separation and must not add secret logging.

When the SH1106 arrives, implement a separate driver with show(rows), columns and rows, then select it in board_config.py. The first OLED milestone can draw the existing text screens. Pixel graphics, font selection, larger menu layout and non-ASCII rendering are separate changes that require testing. Do not assume a different I2C address/controller until the actual display is checked.

No OLED hardware driver is included in v2.6 and no current wiring changed. The existing LCD path remains the hardware fallback.
