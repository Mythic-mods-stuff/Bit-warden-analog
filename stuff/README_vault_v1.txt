PASSWORD VAULT PROTOTYPE V1 — SETUP
==================================

FILES
-----
- code.py: vault firmware; replaces the number-saving test.
- boot.py: enables a separate USB CDC serial data interface for the recovery helper.
- vault_recovery.py: PC helper that clears the failed-PIN attempt counter only.

IMPORTANT: PROTOTYPE ONLY
-------------------------
This is a learning prototype for casual-access testing, not a production password
manager. A 1–10 digit PIN can have little entropy, especially at short lengths.
Someone who copies the SD card can attempt offline PIN guesses. The unauthenticated
PC recovery command can reset the attempt counter; it cannot decrypt the vault or
bypass the PIN check. Someone with physical access and technical skill may modify
the firmware. Do not store important/real passwords in this v1 build.

CRYPTOGRAPHY
------------
- The PIN itself is not stored directly. PBKDF2-HMAC-SHA256 derives keys.
- Credential data is encrypted with AES-CTR and authenticated with HMAC-SHA256.
- The firmware fails closed if aesio or os.urandom is unavailable; it does not
  substitute time/random.random for cryptographic randomness.
- The crypto is a prototype implementation and should be reviewed before v2.
- SD JSON writes are not crash-atomic. Keep backups of test data.

PIN MAPPING PRESERVED FROM YOUR WORKING TEST
-------------------------------------------
LCD I2C: GP1=SCL, GP0=SDA, address 0x27.
Encoder: GP2, GP3, switch GP4 (pull-up).
SD SPI: GP10=SCK, GP11=MOSI, GP12=MISO, GP13=CS, 1 MHz.
Keep your already verified physical wiring unchanged.

INSTALL
-------
1. Keep a backup of the working code_4.py away from the Pico.
2. Copy this file as CIRCUITPY/code.py (replace the SD-number test).
3. Copy boot.py to CIRCUITPY/boot.py. Reboot USB after copying it.
4. For typing credentials, install the Adafruit CircuitPython HID library from
   the bundle matching your CircuitPython version: copy the entire adafruit_hid
   folder into CIRCUITPY/lib/adafruit_hid.
5. Eject CIRCUITPY safely and restart. Use the serial Shell if an error is shown.
6. First boot: set a 1–10 digit PIN and confirm it. Rotate to choose a digit;
   click to append it; hold for about 0.75 seconds to finish entry.

FILES CREATED ON SD
-------------------
/sd/vault_meta.json  Salt, KDF parameters, PIN verifier and attempt count.
/sd/vault_data.json  Encrypted/authenticated credential data.
/sd/settings.json    Non-secret settings (auto-lock interval).
Do not rename or delete these files while the vault is in use.

USING THE UI
------------
- Rotate to move through menus/characters; short click selects.
- Hold the button to go back or finish PIN/text entry.
- Add entry prompts for site/account label, optional username and password.
  The character wheel includes <DEL> and <OK>. Site and password are required.
  Maximum lengths: site 32, username 64, password 64 characters.
- Accounts -> select an entry -> Type username/Type password. The screen asks
  you to focus the target input field and click when ready. Hold to cancel.
- USB HID uses a US keyboard map. Characters may differ on non-US keyboard
  layouts; test in a harmless text field first.
- Settings cycles auto-lock through Off, 30 sec, 1 min, 2 min, 5 min, 10 min.
  The setting persists on the SD card. Manual Lock is in the main menu.
- Five incorrect PIN attempts lock the UI until the PC helper resets the counter.

PC RECOVERY HELPER (ARCH LINUX)
-------------------------------
1. Ensure boot.py is installed and the Pico has restarted.
2. Install pyserial in a virtual environment:
     python -m venv .venv
     . .venv/bin/activate
     python -m pip install pyserial
3. List serial ports:
     python vault_recovery.py
4. Run with the Pico's USB CDC data port shown by the list command. It may be
   /dev/ttyACM1, but don't assume; check the listed ports:
     python vault_recovery.py --port /dev/ttyACM1
5. Expected response: OK LOCKOUT_CLEARED; PIN_STILL_REQUIRED.
The command is deliberately unauthenticated in v1: it resets the attempt counter
only and never sends a PIN or asks the Pico for credentials. It is a test convenience,
not secure recovery. A reset still leaves the PIN required.

FIRST TEST CHECKLIST
--------------------
- Use a disposable PIN and dummy credentials only.
- Restart; confirm correct PIN unlocks and incorrect PIN fails.
- Add a dummy entry and confirm it survives reboot.
- Read vault_data.json with a card reader and ensure dummy username/password are
  not visible as plain text.
- Test five failed attempts, run the helper, and verify the correct PIN is still
  required.
- Test manual lock, configured auto-lock and reboot persistence.
- Test HID typing only in a harmless text field; check keyboard-layout behavior.
- Keep backups. Do not use real credentials until this implementation has been
  tested on the actual Pico and reviewed.
