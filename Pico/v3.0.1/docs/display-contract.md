# OLED display contract

v3.0.1 targets a 128×64 monochrome SH1106 OLED connected over I²C. It is the only display in this design; no character LCD is required. The panel is configured at address `0x3C` on the existing GP0 SDA / GP1 SCL bus. Text labels begin at x=2, one pixel right of the v3.0 origin, to correct the observed slight left shift. The driver accepts screen rows through `show(rows)` and owns OLED rendering. App screen generation remains independent of bus writes, and menu/input, vault and approval decisions stay outside the driver.

The display presents up to eight compact text rows, with 21 monospace characters per row at the current font size. Menus display multiple choices simultaneously and mark the selected choice with `>`. Keep labels concise, omit most section headings and omit position counters. Keep the click/hold hint only on the locked unlock screen. Menus retain a visible Back option.

PINs and passwords remain masked. Editors and safety prompts use concise task-specific instructions; destructive actions and remote approval retain explicit choices. Never display or log secret values. Clip or wrap longer labels in a predictable way so that every screen replaces all previous rows and no stale content remains.

The standalone OLED tester has confirmed basic display output. The integrated firmware still needs physical validation for all menu, editor, recovery, warning and maintenance screens. This contract does not claim Pico 2 WH support.
