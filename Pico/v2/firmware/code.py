"""Password Vault v2.0 review build. Original Pico, LCD, encoder and SPI SD."""
import time
import usb_cdc
from vault_app.board_config import Hardware

hardware = Hardware()
if usb_cdc.console is not None:
    hardware.display.show(["Maintenance mode", "CIRCUITPY available", "Vault is disabled", "Replug without hold"])
    while True:
        time.sleep(0.1)
else:
    try:
        from vault_app.app import App
        App(hardware).run()
    except Exception:
        # Never log exception messages or tracebacks containing secret values.
        try:
            hardware.keyboard.release_all()
        except Exception:
            pass
        hardware.display.show(["Vault stopped", "No further typing", "Restart to retry", "Error: STARTUP"])
        while True:
            time.sleep(0.1)
