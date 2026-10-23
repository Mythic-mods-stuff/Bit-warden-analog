"""Password Vault v2.01. Original Pico, LCD, encoder and SPI SD."""
import time
import usb_cdc
from vault_app.board_config import Hardware

hardware = Hardware()
if usb_cdc.console is not None:
    from vault_app.maintenance import maintenance_lines
    hardware.display.show(maintenance_lines(hardware))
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
        hardware.display.show(["Startup failed", "Vault locked", "Unplug and retry", "Code: STARTUP"])
        while True:
            time.sleep(0.1)
