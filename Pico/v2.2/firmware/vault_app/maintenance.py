"""Non-secret Pico preference; the vault stays closed during USB file access."""
import json
import os


class MaintenanceConfig:
    def __init__(self, path="/vault-maintenance.json"):
        self.path = path

    def read(self, path):
        # Missing, oversized, malformed, or unexpected configuration is Off.
        with open(path, "r") as handle:
            raw = handle.read(129)
        if len(raw) > 128:
            raise ValueError("MAINTENANCE_CONFIG")
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != {"sd_access"}:
            raise ValueError("MAINTENANCE_CONFIG")
        if type(value["sd_access"]) is not bool:
            raise ValueError("MAINTENANCE_CONFIG")
        return value["sd_access"]

    def enabled(self):
        try:
            return self.read(self.path)
        except Exception:
            return False

    def save(self, enabled):
        if type(enabled) is not bool:
            raise ValueError("MAINTENANCE_CONFIG")
        temporary = self.path + ".tmp"
        with open(temporary, "w") as handle:
            json.dump({"sd_access": enabled}, handle)
            handle.flush()
        if self.read(temporary) != enabled:
            raise OSError("MAINTENANCE_VERIFY")
        os.rename(temporary, self.path)
        if self.read(self.path) != enabled:
            raise OSError("MAINTENANCE_VERIFY")


def maintenance_lines(hardware, config=None, reset=None):
    """Mount for host writes only when enabled; never run the vault or format."""
    config = config if config is not None else MaintenanceConfig()
    if reset is None:
        from vault_app.reset import Reset
        reset = Reset(hardware)
    lines = ["Maintenance mode", "Pico files: ready", "SD access: Off", "Unplug to exit"]
    try:
        if reset.pending():
            lines[2] = "SD: reset pending"
        elif config.enabled():
            # In CircuitPython 10, readonly=True grants USB host write ownership
            # and denies CircuitPython writes. No vault files are opened here.
            hardware.connect_sd(readonly=True)
            lines[2] = "SD files: ready"
            lines[3] = "Eject both, unplug"
    except Exception:
        lines[2] = "SD: check card"
        lines[3] = "Replug to retry"
    return lines
