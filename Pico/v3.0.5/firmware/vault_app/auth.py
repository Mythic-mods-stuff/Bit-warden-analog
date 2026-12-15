"""Casual-access delay only: copied storage and physical reflashing bypass it."""
import os
from vault_app.storage import exists, read_json, write_checked


class Attempts:
    def __init__(self, root="/"):
        self.paths = (root.rstrip("/") + "/vault-attempts-a.json",
                      root.rstrip("/") + "/vault-attempts-b.json")

    def count(self):
        values = []
        for path in self.paths:
            if exists(path):
                try:
                    value = read_json(path)
                    count = value["failures"]
                    if type(count) is not int or not 0 <= count <= 1000:
                        raise ValueError("COUNTER")
                    values.append(count)
                except Exception:
                    values.append(1000)  # Corruption never means zero attempts.
        return max(values) if values else 0

    def record(self, count):
        count = min(count, 1000)
        # Two copies, each verified. Never overwrite both before verifying one.
        for path in self.paths:
            write_checked(path, {"failures": count})

    def failed(self):
        count = self.count() + 1
        self.record(count)
        return self.delay()

    def clear(self):
        self.record(0)

    def delay(self):
        count = self.count()
        return min(60, 2 ** min(count, 6)) if count else 0
