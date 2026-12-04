"""Alternating complete snapshots. Damaged artifacts require explicit recovery."""
import os
import json
from vault_app import crypto

LIMIT = 24576


def exists(path):
    try:
        os.stat(path)
        return True
    except OSError as exc:
        if exc.args and exc.args[0] == 2:
            return False
        raise


def read_json(path):
    if os.stat(path)[6] > LIMIT:
        raise ValueError("FILE_TOO_LARGE")
    with open(path, "r") as handle:
        return json.load(handle)


def write_checked(path, value):
    with open(path, "w") as handle:
        json.dump(value, handle)
        handle.flush()
    if read_json(path) != value:
        raise OSError("VERIFY_FAILED")


class Store:
    def __init__(self, root="/sd/pico-vault", sd_root="/sd"):
        self.root = root
        self.sd_root = sd_root
        self.slot = None
        self.generation = 0

    def path(self, name):
        return self.root + "/" + name

    def status(self):
        if exists(self.root):
            names = os.listdir(self.root)
            if names:
                return "v2"
            # A pre-existing empty directory could be interrupted setup.
            return "incomplete"
        legacy = [exists(self.sd_root + "/" + n) for n in ("vault_meta.json", "vault_data.json")]
        if all(legacy):
            return "legacy"
        if any(legacy):
            return "incomplete"
        return "new"

    def candidates(self):
        candidates = []
        damaged = exists(self.path("write.pending"))
        for slot in ("a", "b"):
            path = self.path("vault-" + slot + ".json")
            if exists(path):
                try:
                    blob = crypto.check_header(read_json(path))
                    candidates.append((slot, blob))
                except Exception:
                    damaged = True
        candidates.sort(key=lambda item: item[1]["generation"], reverse=True)
        if not candidates:
            raise crypto.IntegrityError("NO_SNAPSHOT")
        if len(candidates) == 2:
            a, b = candidates[0][1], candidates[1][1]
            if a["generation"] == b["generation"] or any(a[k] != b[k] for k in ("salt", "iterations", "verifier")):
                raise crypto.IntegrityError("CONFLICT")
        return candidates, damaged

    def open(self, pin, recovery=False):
        if exists(self.path("replace.pending")):
            if not recovery:
                raise crypto.IntegrityError("RECOVERY_REQUIRED")
            return self.recover_replacement(pin)
        candidates, damaged = self.candidates()
        if damaged and not recovery:
            raise crypto.IntegrityError("RECOVERY_REQUIRED")
        keys = crypto.unlock_keys(candidates[0][1], pin)
        selected = None
        for slot, blob in candidates:
            try:
                payload = crypto.unseal(blob, keys)
                if selected is None:
                    selected = (slot, blob, payload)
            except Exception:
                if not recovery:
                    raise crypto.IntegrityError("RECOVERY_REQUIRED")
        if selected is None:
            raise crypto.IntegrityError("NO_AUTHENTIC_SNAPSHOT")
        slot, blob, payload = selected
        self.slot, self.generation = slot, blob["generation"]
        material = {k: blob[k] for k in ("salt", "iterations", "verifier")}
        return payload, material, keys

    def save(self, payload, material, keys):
        target = "b" if self.slot == "a" else "a"
        blob = crypto.seal(payload, material, keys, self.generation + 1)
        if not exists(self.root):
            os.mkdir(self.root)
        # Persist intent first. A partial write forces a deliberate recovery UI.
        write_checked(self.path("write.pending"), {"target": target})
        path = self.path("vault-" + target + ".json")
        write_checked(path, blob)
        if crypto.unseal(read_json(path), keys) != payload:
            raise OSError("VERIFY_FAILED")
        os.remove(self.path("write.pending"))
        self.slot, self.generation = target, blob["generation"]

    def legacy(self, pin):
        return crypto.legacy_open(read_json(self.sd_root + "/vault_meta.json"),
                                  read_json(self.sd_root + "/vault_data.json"), pin)

    def export_snapshot(self, keys):
        blob = crypto.check_header(read_json(self.path("vault-" + self.slot + ".json")))
        crypto.unseal(blob, keys)
        if blob["generation"] != self.generation:
            raise crypto.IntegrityError("SNAPSHOT_CHANGED")
        return blob

    def replace(self, payload, material, keys):
        generation = self.generation
        for name in ("vault-a.json", "vault-b.json"):
            try:
                generation = max(generation, crypto.check_header(read_json(self.path(name)))["generation"])
            except (OSError, ValueError, crypto.IntegrityError):
                pass
        blob = crypto.seal(payload, material, keys, generation + 1)
        if not exists(self.root):
            os.mkdir(self.root)
        write_checked(self.path("replacement.json"), blob)
        if crypto.unseal(read_json(self.path("replacement.json")), keys) != payload:
            raise OSError("VERIFY_FAILED")
        write_checked(self.path("replace.pending"), {"version": 1})
        self.finish_replacement(blob, payload, keys)

    def finish_replacement(self, blob, payload, keys):
        material = {k: blob[k] for k in ("salt", "iterations", "verifier")}
        generation = blob["generation"]
        for name, number in (("vault-a.json", generation), ("vault-b.json", generation + 1)):
            value = crypto.seal(payload, material, keys, number)
            write_checked(self.path(name), value)
            if crypto.unseal(read_json(self.path(name)), keys) != payload:
                raise OSError("VERIFY_FAILED")
            value = None
        if exists(self.path("write.pending")):
            os.remove(self.path("write.pending"))
        os.remove(self.path("replace.pending"))
        self.slot, self.generation = "b", generation + 1
        if exists(self.path("replacement.json")):
            os.remove(self.path("replacement.json"))

    def recover_replacement(self, pin):
        authenticated = []
        for name in ("replacement.json", "vault-a.json", "vault-b.json"):
            try:
                blob = crypto.check_header(read_json(self.path(name)))
                keys = crypto.unlock_keys(blob, pin)
                payload = crypto.unseal(blob, keys)
                authenticated.append((blob, payload, keys))
            except (crypto.WrongPIN, crypto.IntegrityError, OSError, ValueError):
                pass
        if not authenticated:
            raise crypto.WrongPIN()
        blob, payload, keys = max(authenticated, key=lambda item: item[0]["generation"])
        self.finish_replacement(blob, payload, keys)
        return payload, {k: blob[k] for k in ("salt", "iterations", "verifier")}, keys
