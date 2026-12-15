# OLED display contract

v3.0.5 targets a 128×64 monochrome SH1106 OLED connected over I²C on the Pico WH and Pico 2 WH. It is the only display in this design; no character LCD is required. The panel is configured at address `0x3C` on GP0 SDA and GP1 SCL. Text labels begin at x=2. The driver exposes seven complete eight-pixel text rows. Every row is passed to the label at a fixed width of 21 characters, including trailing spaces, so shrinking text redraws its previous full-width area. Automatic refresh is disabled; `show(rows)` updates all seven labels and requests one display refresh after the batch.

Menus display multiple choices simultaneously. Each choice reserves two characters for its selection marker (`> ` or two spaces), so every label starts in the same column. Keep labels concise, omit most section headings and position counters, and keep the click/hold hint only on the locked unlock screen. Menus retain a visible Back option.

PINs and passwords remain masked. Editors and safety prompts use concise task-specific instructions; destructive actions and remote approval retain explicit choices. Never display or log secret values. Every screen replaces all previous rows to prevent stale content.

The standalone OLED tester and the integrated OLED display are confirmed working. The owner reports v3.0.5 works perfectly on Pico 2 WH.
