def failure_notice(state, exception, typing=False, reset=False):
    if reset:
        return ("Reset unfinished", "Vault stays locked", "Reboot to retry", "boot")
    if isinstance(exception, MemoryError):
        return ("Low memory", "Vault locked", "Reboot to retry", "locked")
    if typing or state in ("typing", "type_confirm", "remote_countdown", "remote_typing", "remote_focus"):
        return ("USB typing failed", "Text may be partial", "Check USB and target", "locked")
    saving = state in ("save_entry", "delete_confirm", "timeout", "layout", "confirm_pin", "remote_saving")
    code = exception.args[0] if exception.args else None
    if saving and isinstance(exception, ValueError) and code == "VAULT_FULL":
        return ("Vault capacity full", "Entry or byte limit", "Nothing new saved", "boot")
    if isinstance(exception, OSError):
        if code == 30:
            return ("Storage read-only", "Exit maintenance", "Reconnect normally", "boot")
        if code == 28:
            return ("Storage full", "Save not confirmed", "Check card space", "boot")
        if saving:
            return ("Save not confirmed", "Check SD connection", "Reboot and check", "boot")
        if state in ("settings", "companion_settings"):
            return ("Setting not saved", "Check Pico storage", "Reboot and check", "locked")
        return ("Storage I/O failed", "Check card and Pico", "Reboot to retry", "boot")
    if state == "boot":
        return ("Startup failed", "Check firmware files", "Reboot to retry", "boot")
    return ("Action failed", "Vault locked", "Reboot to retry", "locked")
