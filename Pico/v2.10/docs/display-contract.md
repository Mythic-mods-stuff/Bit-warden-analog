# LCD interface design

The v2.10 interface targets the existing 20×4 character LCD. App.frame(now) produces rows without writing the bus, App.render(now) sends them to hw.display.show(rows), and the LCD driver owns cursor addressing and cached writes. Keep menus, input semantics, vault data and approval decisions outside the driver.

Menu screens show as many choices as fit in the remaining rows, with `>` marking the current choice. The locked start screen shows the Vault locked heading and the click/hold hint. Context titles remain on screens where they identify an account, setting or safety decision. There are no position counters, and ordinary menus do not include separate Back items.

Editors show the title, current value, selected character/action and a consistent turn/click hint. PINs and passwords remain masked. Cursor movement and random generation use short task-specific prompts. Destructive actions still present Cancel first and require a second explicit action. Remote typing approvals retain explicit Reject and Approve choices.

The current 20×4 LCD maps unsupported non-ASCII characters to question marks. Keep display strings within the physical width and do not log secrets. Every screen should fill all four rows so stale text is cleared by the driver.

The SH1106 panel is a separate future display path. It needs a separate driver with show(rows), columns and rows, selected in board_config.py only after hardware validation. No OLED/Pico 2 driver is included in this release.
