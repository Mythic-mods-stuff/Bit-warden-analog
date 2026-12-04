"""Whole SD filesystem format, tracked in Pico flash, never auto-resumed."""
import os
from vault_app.storage import exists


class Reset:
    def __init__(self, hardware, pico_root="/", sd_root="/sd"):
        self.hardware = hardware
        self.sd_root = sd_root
        self.markers = tuple(pico_root.rstrip("/") + "/vault-reset-" + n + ".pending" for n in ("a", "b"))

    def pending(self):
        return any(exists(path) for path in self.markers)

    def begin(self):
        for path in self.markers:
            with open(path, "w") as handle:
                handle.write("FORMAT_ENTIRE_SD\n")
                handle.flush()
            with open(path, "r") as handle:
                if handle.read() != "FORMAT_ENTIRE_SD\n":
                    raise OSError("RESET_MARKER")

    def execute(self):
        if not self.pending():
            raise RuntimeError("RESET_NOT_ARMED")
        self.hardware.format_sd()
        if os.listdir(self.sd_root):
            raise OSError("FORMAT_NOT_EMPTY")
        # Confirm the new filesystem is writable and reads back correctly.
        probe = self.sd_root + "/reset-check.tmp"
        with open(probe, "w") as handle:
            handle.write("reset-check")
            handle.flush()
        with open(probe, "r") as handle:
            if handle.read() != "reset-check":
                raise OSError("FORMAT_VERIFY")
        os.remove(probe)
        if os.listdir(self.sd_root):
            raise OSError("FORMAT_NOT_EMPTY")
        # Markers are removed by finish(), after authentication state is reset.

    def finish(self):
        for path in self.markers:
            if exists(path):
                os.remove(path)
        if self.pending():
            raise OSError("RESET_PENDING")
