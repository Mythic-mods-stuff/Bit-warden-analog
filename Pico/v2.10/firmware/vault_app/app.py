import gc
import json
import time
from vault_app import crypto
from vault_app.errors import failure_notice
from vault_app.auth import Attempts
from vault_app.companion import StatusProtocol
from vault_app.hid import Sender, plan_output, OutputPlan, SequencePlan
from vault_app.browser_config import BrowserConfig
from vault_app.typing_config import TypingConfig
from vault_app.input import Input
from vault_app.maintenance import MaintenanceConfig
from vault_app.pairing import Pairing
from vault_app.reset import Reset
from vault_app.screens import Editor, Menu
from vault_app.settings import AUTOLOCK, DEFAULT_SETTINGS, MAX_ENTRIES, MIN_PIN, MAX_PIN, VERSION, MAX_FIELD
from vault_app.storage import Store
from vault_app.entry_options import default_sequence, validate_options, step_label


class App:
    def __init__(self, hardware):
        self.hw = hardware
        self.input = Input(hardware.encoder, hardware.button, time.monotonic(),
                           getattr(hardware, "encoder_counts_per_step", 1))
        self.reset = Reset(hardware)
        self.attempts = Attempts()
        self.maintenance = MaintenanceConfig()
        self.browser_config = BrowserConfig()
        self.typing_config = TypingConfig()
        self.store = Store()
        self.sender = None
        self.pairing = Pairing()
        self.companion = None
        self.remote_armed = False
        self.remote_choice = False
        self.remote_details = None
        self.remote_plan = None
        self.remote_return = None
        self.state = "boot"
        self.screen = None
        self.selections = {}
        self.entries = []
        self.folder_filter = None
        self.favourites_only = False
        self.keys = None
        self.material = None
        self.settings = dict(DEFAULT_SETTINGS)
        self.unlocked = False
        self.last_activity = time.monotonic()
        self.delay_until = 0
        self.pending_pin = ""
        self.import_entries = None
        self.draft = None
        self.entry_index = None
        self.editing = False
        self.recovery = False
        self.usb_was_connected = hardware.usb_connected()

    def menu(self, state, title, items):
        self.state = state
        hidden_titles = ("main", "accounts", "settings", "security", "typing", "entry_settings", "folders")
        self.screen = Menu(title, items, self.selections.get(state, 0),
                           show_title=state not in hidden_titles, show_controls=state == "locked")
        self.input.reset()

    def notice(self, title, second, third="", target="boot"):
        self.state = "notice"
        self.screen = None
        self.notice_lines = [title, second, third, "Click to continue"]
        self.notice_return = target

    def clear_session(self):
        if self.companion is not None:
            self.companion.cancel()
            self.companion.management.clear()
        self.remote_plan = None
        self.remote_return = None
        self.remote_details = None
        self.unlocked = False
        self.keys = None
        self.material = None
        self.entries = []
        self.folder_filter = None
        self.favourites_only = False
        self.draft = None
        self.pending_pin = ""
        self.import_entries = None
        self.screen = None
        self.selections = {}
        self.entry_index = None
        self.recovery = False
        if self.sender is not None:
            try:
                self.sender.cancel()
            except Exception:
                pass
        gc.collect()

    def lock(self):
        self.clear_session()
        self.route("locked")

    def initialize(self):
        self.clear_session()
        self.store = Store()
        pending = self.reset.pending()
        try:
            self.hw.connect_sd()
        except Exception:
            if pending and self.hw.sd is not None:
                self.route("reset_warning")
            else:
                self.notice("SD not ready", "Check card and wires", "Unplug and retry")
            return
        if pending:
            self.route("reset_warning")
            return
        self.delay_until = time.monotonic() + self.attempts.delay()
        status = self.store.status()
        if status == "new":
            self.menu("welcome", "New vault", [("Create new PIN", "setup"), ("Device information", "info")])
        elif status == "legacy":
            self.menu("legacy", "v1.1 vault found", [("Import into v2", "import"), ("Device information", "info")])
        elif status == "incomplete":
            self.notice("Vault files missing", "Keep the SD files", "Restore from backup")
        else:
            self.route("locked")

    def route(self, state):
        if state == "boot":
            self.initialize()
        elif state == "locked":
            self.menu("locked", "Vault locked", [("Unlock", "unlock"), ("About", "info")])
        elif state == "main":
            self.menu("main", "Vault", [("Credentials", "accounts"),
                                         ("Settings", "settings"), ("Lock", "lock")])
        elif state == "accounts":
            self.order = sorted([i for i, entry in enumerate(self.entries) if (self.folder_filter is None or entry.get("folder", "") == self.folder_filter) and (not self.favourites_only or entry.get("favourite", False))], key=lambda i: (not self.entries[i].get("favourite", False), self.entries[i]["site"].lower()))
            items = [(("* " if self.entries[i].get("favourite", False) else "") + self.entries[i]["site"], "entry:" + str(i)) for i in self.order]
            items.extend([("Add credential", "add"), ("Categories", "folders")])
            self.menu("accounts", "Credentials", items)
        elif state == "folders":
            folders = sorted(set(entry.get("folder", "") for entry in self.entries if entry.get("folder", "")))
            self.menu("folders", "Categories", [("All accounts", "folder_all"), ("Favourites: " + ("On" if self.favourites_only else "Off"), "favourites_filter"), ("Unfiled", "folder_filter:")] + [(name, "folder_filter:" + name) for name in folders])
        elif state == "detail":
            entry = self.entries[self.entry_index]
            self.menu("detail", entry["site"], [("Type username", "type:username"), ("Type password", "type:password"),
                                                ("Both + Enter", "type:both"), ("More", "entry_settings")])
        elif state == "entry_settings":
            entry = self.entries[self.entry_index]
            self.menu("entry_settings", "Entry options", [("Type custom", "type:custom"),
                                                            ("Favourite: " + ("On" if entry.get("favourite", False) else "Off"), "favourite"),
                                                            ("Folder", "folder_edit"), ("View username", "metadata"),
                                                            ("Edit", "edit"), ("Update from PC", "update_pc"),
                                                            ("Delete", "delete")])
        elif state == "settings":
            self.menu("settings", "Settings", [("Security", "security"), ("Typing", "typing"),
                                                ("PC connection", "companion_settings"),
                                                ("SD access: " + ("On" if self.maintenance.enabled() else "Off"), "maintenance_sd"),
                                                ("About", "info")])
        elif state == "security":
            self.menu("security", "Security", [("Auto-lock", "timeout"), ("Change PIN", "change_pin"), ("Erase SD card", "reset_warning")])
        elif state == "typing":
            self.menu("typing", "Typing", [("Keyboard: " + self.settings["keyboard_layout"], "layout"),
                                             ("Instant typing: " + ("On" if self.typing_config.enabled() else "Off"), "instant_typing"),
                                             ("Firefox focus: " + ("On" if self.browser_config.enabled() else "Off"), "browser_focus")])
        elif state == "companion_settings":
            paired = self.pairing.read() is not None
            items = [("Forget paired PC", "forget_pc")] if paired else [("Pair computer", "pair_pc")]
            self.menu("companion_settings", "PC: " + ("Paired" if paired else "Not paired"), items)
        elif state == "timeout":
            items = [("Off" if seconds == 0 else str(seconds) + " seconds", "seconds:" + str(seconds)) for seconds in AUTOLOCK]
            self.menu("timeout", "Auto-lock", items)
        elif state == "layout":
            self.menu("layout", "Keyboard layout", [("US", "layout:US"), ("German ISO", "layout:DE")])
        elif state == "info":
            target = "settings" if self.unlocked else "boot"
            self.notice("Pico vault " + VERSION, "RP2040 / LCD 20x4", "USB companion v0.9", target)
        elif state == "change_pin":
            if not self.unlocked:
                self.lock()
                return
            self.state = "pin_current"
            self.screen = Editor("Current PIN", limit=MAX_PIN, minimum=1, secret=True, pin=True)
        elif state == "setup":
            self.pending_pin = ""
            self.state = "new_pin"
            self.screen = Editor("Create PIN (6-10)", limit=MAX_PIN, minimum=MIN_PIN, secret=True, pin=True)
        elif state in ("unlock", "import"):
            if time.monotonic() < self.delay_until:
                self.state = "delay"
                self.delay_return = state
                self.screen = None
            else:
                self.state = "import_pin" if state == "import" else "unlock_pin"
                self.screen = Editor("Old PIN" if state == "import" else "Unlock PIN", limit=MAX_PIN, minimum=1, secret=True, pin=True)
        elif state == "recovery":
            self.menu("recovery", "Vault needs recovery", [("Cancel", "boot"), ("Recover saved copy", "recover")])
        elif state == "reset_warning":
            self.menu("reset_warning", "Erase entire SD?", [("Cancel", "reset_cancel"), ("Erase all files", "reset_hold")])
            self.screen.selected = 0
        elif state == "reset_hold":
            self.state = "reset_hold"
            self.screen = None
        else:
            raise ValueError("SCREEN")

    def save_payload(self, entries=None, settings=None):
        payload = {"entries": self.entries if entries is None else entries,
                   "settings": self.settings if settings is None else settings}
        self.store.save(payload, self.material, self.keys)
        if self.companion is not None:
            self.companion.management.clear()
        self.entries = payload["entries"]
        self.settings = payload["settings"]
        self.last_activity = time.monotonic()

    def start_edit(self, editing):
        if not editing and len(self.entries) >= MAX_ENTRIES:
            self.notice("Vault full", "Limit: 24 entries", target="main")
            return
        self.editing = editing
        self.draft = dict(self.entries[self.entry_index]) if editing else {"site": "", "username": "", "password": ""}
        self.field_index = 0
        self.edit_field()

    def edit_field(self):
        field = ("site", "username", "password")[self.field_index]
        self.state = "edit_field"
        self.screen = Editor({"site": "Account/site", "username": "Username", "password": "Password"}[field],
                             value=self.draft[field], limit=32 if field == "site" else MAX_FIELD,
                             minimum=0 if field == "username" else 1, secret=field == "password",
                             allow_random=field in ("username", "password"), layout=self.settings["keyboard_layout"])

    def failed_pin(self, target):
        self.delay_until = time.monotonic() + self.attempts.failed()
        self.pending_pin = ""
        self.import_entries = None
        self.notice("Wrong PIN", "Wait before retry", target=target)

    def editor_done(self):
        value = self.screen.value
        self.screen.value = ""
        self.screen = None
        if self.state == "pin_current":
            try:
                crypto.unlock_keys(self.store.export_snapshot(self.keys), value)
            except crypto.WrongPIN:
                self.lock()
                self.failed_pin("unlock")
                return
            self.state = "pin_new"
            self.screen = Editor("New PIN (6-10)", limit=MAX_PIN, minimum=MIN_PIN, secret=True, pin=True)
        elif self.state == "pin_new":
            self.pending_pin = value
            self.state = "pin_confirm"
            self.screen = Editor("Confirm new PIN", limit=MAX_PIN, minimum=MIN_PIN, secret=True, pin=True)
        elif self.state == "pin_confirm":
            first, self.pending_pin = self.pending_pin, ""
            if value != first:
                self.notice("PIN mismatch", "PIN unchanged", target="security")
                return
            self.hw.display.show(["Changing PIN", "Keep power connected", "Verifying replacement", "Please wait"])
            material, keys = crypto.new_material(value)
            self.store.replace({"entries": self.entries, "settings": self.settings}, material, keys)
            self.attempts.clear()
            self.lock()
            self.notice("PIN changed", "Unlock with new PIN", "Old backups: old PIN", "locked")
        elif self.state == "restore_pin":
            item = self.companion.pending
            if item is None or item.get("kind") != "restore" or item.get("state") != "pin":
                self.clear_transfer_editor()
                return
            blob = crypto.check_header(json.loads(item.pop('data')))
            try:
                keys = crypto.unlock_keys(blob, value)
                payload = crypto.unseal(blob, keys)
            except crypto.WrongPIN:
                self.companion.cancel()
                self.clear_session()
                self.failed_pin("locked")
                return
            except Exception:
                self.companion.cancel()
                self.clear_session()
                self.notice("Backup invalid", "Vault not replaced", target="locked")
                return
            material = {k: blob[k] for k in ("salt", "iterations", "verifier")}
            blob = None
            self.entries = []
            self.keys = None
            self.material = None
            self.unlocked = False
            gc.collect()
            self.hw.display.show(["Restoring vault", "Keep power connected", "Verifying SD writes", "Please wait"])
            item['state'] = 'uncertain'
            try:
                self.store.replace(payload, material, keys)
            except Exception:
                self.clear_session()
                item['state'] = 'uncertain'
                self.notice("Restore interrupted", "Keep SD files", "Use saved-copy recovery", "locked")
                return
            self.attempts.clear()
            self.clear_session()
            item['state'] = 'saved'
            self.notice("Backup restored", "Unlock with backup PIN", target="locked")
        elif self.state == "new_pin":
            self.pending_pin = value
            self.state = "confirm_pin"
            self.screen = Editor("Confirm new PIN", limit=MAX_PIN, minimum=MIN_PIN, secret=True, pin=True)
        elif self.state == "confirm_pin":
            first, self.pending_pin = self.pending_pin, ""
            if value != first:
                self.notice("PIN mismatch", "Enter a new PIN", target="setup")
                return
            self.hw.display.show(["Creating vault", "Encryption on Pico", "Please wait", ""])
            material, keys = crypto.new_material(value)
            entries = self.import_entries if self.import_entries is not None else []
            payload = {"entries": entries, "settings": dict(DEFAULT_SETTINGS)}
            self.store.save(payload, material, keys)
            self.attempts.clear()
            imported = self.import_entries is not None
            self.clear_session()
            self.notice("Vault created", "Unlock with new PIN", "v1.1 files retained" if imported else "", "locked")
        elif self.state == "import_pin":
            self.hw.display.show(["Checking old vault", "Read-only import", "Please wait", ""])
            try:
                entries = self.store.legacy(value)
            except crypto.WrongPIN:
                self.failed_pin("import")
                return
            self.import_entries = entries
            self.route("setup")
        elif self.state == "unlock_pin":
            self.hw.display.show(["Unlocking", "Checking integrity", "Please wait", ""])
            try:
                payload, material, keys = self.store.open(value, self.recovery)
            except crypto.WrongPIN:
                self.failed_pin("unlock")
                return
            except Exception:
                self.recovery = False
                self.route("recovery")
                return
            self.attempts.clear()
            if self.recovery:
                self.store.save(payload, material, keys)
            self.entries, self.settings = payload["entries"], payload["settings"]
            self.material, self.keys = material, keys
            self.recovery = False
            self.unlocked = True
            self.last_activity = time.monotonic()
            self.route("main")
        elif self.state == "folder_edit":
            entry = dict(self.entries[self.entry_index])
            entry["folder"] = value
            try:
                validate_options(entry)
            except ValueError:
                self.state = "folder_edit"
                self.screen = Editor("Folder (ASCII)", value=value, limit=20)
                self.screen.notice = "Use plain ASCII"
                return
            entries = list(self.entries)
            entries[self.entry_index] = entry
            self.save_payload(entries=entries)
            self.notice("Folder saved", value or "Unfiled", target="detail")
        elif self.state == "edit_field":
            field = ("site", "username", "password")[self.field_index]
            if field == "site" and not value.strip():
                self.edit_field()
                self.screen.notice = "Name cannot be blank"
                return
            self.draft[field] = value
            self.field_index += 1
            if self.field_index < 3:
                self.edit_field()
            else:
                self.menu("save_entry", "Save " + self.draft["site"], [("Save", "save_entry"), ("Cancel", "cancel_edit")])

    def start_typing(self):
        if not self.hw.usb_connected():
            self.notice("USB not ready", "Nothing sent", target="detail")
            return
        entry = self.entries[self.entry_index]
        if self.typing_mode in ("username", "both") and not entry["username"]:
            self.notice("No username saved", "Edit this entry", "Nothing sent", "detail")
            return
        if self.typing_mode in ("password", "both") and not entry["password"]:
            self.notice("No password saved", "Edit this entry", "Nothing sent", "detail")
            return
        try:
            if self.typing_mode in ("both", "custom") and self.browser_config.enabled():
                self.notice("Firefox focus is On", "Disable for custom" if self.typing_mode == "custom" else "Use companion + add-on", "No Tab fallback", "detail")
                return
            layout = self.entry_layout(entry)
            plan = SequencePlan(entry, layout) if self.typing_mode == "custom" else OutputPlan(entry["username"], entry["password"], self.typing_mode, layout)
        except ValueError as exc:
            reason = exc.args[0] if exc.args else None
            if reason == "UNSUPPORTED_CHARACTER":
                self.notice("Unsupported symbol", "Layout: " + self.settings["keyboard_layout"], "Nothing sent", "detail")
            elif reason == "LAYOUT":
                self.notice("Unknown key layout", "Choose US or German", "Nothing sent", "detail")
            else:
                self.notice("Cannot type entry", "Check entry fields", "Nothing sent", "detail")
            return
        if self.sender is None:
            self.sender = Sender(self.hw.connect_keyboard())
        self.local_due = time.monotonic() + (entry.get("typing_delay") or 0)
        self.sender.start(plan, self.local_due)
        self.state = "typing"
        self.screen = None

    def full_reset(self):
        if not self.unlocked and not self.reset.pending():
            raise RuntimeError("RESET_REQUIRES_UNLOCK")
        self.hw.display.show(["Formatting ENTIRE SD", "Do not remove power", "All files are erased", "Please wait"])
        self.clear_session()
        self.reset.begin()
        self.reset.execute()
        self.attempts.clear()
        self.pairing.forget()
        self.maintenance.save(False)
        self.browser_config.save(False)
        self.typing_config.save(True)
        self.reset.finish()
        self.store = Store()
        self.settings = dict(DEFAULT_SETTINGS)
        self.delay_until = 0
        self.notice("SD reset complete", "Create a new PIN", "All SD files removed", "setup")

    def validate_remote(self, entry, replacing=None):
        crypto.check_entries([entry])
        if replacing is None and len(self.entries) >= MAX_ENTRIES:
            raise ValueError("VAULT_FULL")
        for index, existing in enumerate(self.entries):
            if index == replacing:
                continue
            if existing["site"].lower() == entry["site"].lower() and existing["username"] == entry["username"]:
                raise ValueError("DUPLICATE")
        if any(ord(c) > 126 for c in entry["site"]):
            raise ValueError("UNSUPPORTED_CHARACTER")
        if "sequence" in entry:
            SequencePlan(entry, self.entry_layout(entry))
        OutputPlan(entry["username"], entry["password"], "password", self.entry_layout(entry))
        if entry["username"]:
            OutputPlan(entry["username"], entry["password"], "username", self.entry_layout(entry))

    def save_remote(self, entry):
        if not self.unlocked or self.state != "remote_saving":
            raise ValueError("LOCKED")
        self.validate_remote(entry)
        self.hw.display.show(["Saving encrypted", "Verifying SD write", "Keep USB connected", "Please wait"])
        self.save_payload(entries=self.entries + [dict(entry)])

    def validate_selected(self, target, selected=True):
        index, generation = target
        if not self.unlocked or (selected and self.entry_index != index) or self.store.generation != generation or not 0 <= index < len(self.entries):
            raise ValueError("TARGET_CHANGED")
        entry = self.entries[index]
        if any(ord(c) < 32 or ord(c) > 126 for c in entry["site"]):
            raise ValueError("UNSUPPORTED_CHARACTER")
        return entry

    def delete_remote(self, target):
        if self.state != "remote_saving":
            raise ValueError("LOCKED")
        self.validate_selected(target)
        entries = list(self.entries)
        entries.pop(target[0])
        self.hw.display.show(["Deleting entry", "Verifying SD write", "Keep USB connected", "Please wait"])
        self.save_payload(entries=entries)

    def typing_plan(self, target, mode):
        entry = self.validate_selected(target, selected=False)
        return SequencePlan(entry, self.entry_layout(entry)) if mode == "custom" else OutputPlan(entry["username"], entry["password"], mode, self.entry_layout(entry))

    def start_remote_typing(self, target, mode, delay):
        self.validate_selected(target)
        self.remote_plan = self.typing_plan(target, mode)
        self.remote_due = time.monotonic() + delay
        self.state = "remote_countdown"
        self.screen = None

    def request_browser_focus(self, phase):
        self.remote_plan = None
        item = self.companion.pending
        item['state'] = 'focus'
        item['focus_phase'] = phase
        item['focus_ticket'] = crypto.hex_encode(crypto.random_bytes(16))
        item['focus_until'] = time.monotonic() + 15
        self.state = 'remote_focus'
        self.screen = None

    def confirm_browser_focus(self, ticket, phase):
        item = self.companion.pending
        if self.state != 'remote_focus' or item is None or item.get('state') != 'focus' or item.get('focus_phase') != phase or item.get('focus_ticket') != ticket or time.monotonic() >= item['focus_until']:
            raise ValueError('FOCUS_EXPIRED')
        self.validate_selected(item['target'])
        entry = self.entries[item['target'][0]]
        plan = OutputPlan(entry['username'], entry['password'], phase, self.entry_layout(entry), enter=phase == 'password')
        if self.sender is None:
            self.sender = Sender(self.hw.connect_keyboard())
        self.sender.start(plan, time.monotonic())
        item['state'] = 'typing'
        item['started'] = True
        item['sent_phase'] = phase
        item.pop('focus_ticket', None)
        self.state = 'remote_typing'

    def review_username(self, username, extra=""):
        safe = "".join(c if 32 <= ord(c) <= 126 else "\\u%04x" % ord(c) for c in username)
        self.remote_details = [safe[i:i + 40] for i in range(0, len(safe), 40)] or ["(empty username)"]
        if extra:
            self.remote_details.extend(extra[i:i + 40] for i in range(0, len(extra), 40))
        self.remote_page = 0
        self.remote_option = 0

    def validate_update(self, changes, target, selected=True):
        if not self.unlocked or not isinstance(changes, dict) or not changes or not set(changes).issubset({"username", "password", "folder", "favourite", "sequence", "typing_delay", "typing_layout"}):
            raise ValueError("BAD_REQUEST")
        index, generation = target
        if (selected and self.entry_index != index) or self.store.generation != generation or not 0 <= index < len(self.entries):
            raise ValueError("TARGET_CHANGED")
        entry = dict(self.entries[index])
        entry.update(changes)
        self.validate_remote(entry, replacing=index)
        return entry

    def save_update(self, changes, target):
        if self.state != "remote_saving":
            raise ValueError("LOCKED")
        entry = self.validate_update(changes, target)
        entries = list(self.entries)
        entries[target[0]] = entry
        self.hw.display.show(["Saving encrypted", "Verifying SD write", "Keep USB connected", "Please wait"])
        self.save_payload(entries=entries)

    def remote_saving(self):
        self.state = "remote_saving"
        self.screen = None

    def remote_saved(self):
        deleted = self.companion is not None and self.companion.pending is not None and self.companion.pending["kind"] == "delete"
        target = self.remote_return or "main"
        self.remote_return = None
        self.notice("Entry deleted" if deleted else "Entry saved", "SD write verified", target=target)

    def remote_save_failed(self):
        self.clear_session()
        self.notice("Save not confirmed", "Keep SD files", "Reboot and check")

    def show_remote(self, title, text):
        self.remote_details = None
        self.state = "remote_confirm"
        self.screen = None
        self.remote_title = title
        self.remote_text = text
        self.remote_choice = False
        self.remote_armed = False
        self.input.reset()

    def remote_ended(self):
        target = self.remote_return
        self.remote_return = None
        self.remote_plan = None
        if self.state in ("remote_typing", "remote_focus") and self.sender is not None:
            try:
                self.sender.cancel()
            except Exception:
                pass
        if self.state in ("pair_wait", "remote_confirm", "update_wait", "remote_saving", "remote_countdown", "remote_typing", "remote_focus", "restore_pin"):
            self.route(target or ("main" if self.unlocked else "locked"))

    def action(self, action):
        if action == "back":
            target = {"locked": "locked", "main": "main", "accounts": "main", "detail": "accounts",
                      "entry_settings": "detail", "folders": "accounts", "settings": "main",
                      "security": "settings", "typing": "settings", "timeout": "security", "layout": "typing", "legacy": "boot",
                      "welcome": "boot", "recovery": "boot", "reset_warning": "reset_cancel",
                      "companion_settings": "settings", "forget_confirm": "companion_settings",
                      "type_confirm": "detail", "delete_confirm": "detail", "save_entry": "cancel_edit"}.get(self.state, "locked")
            self.action(target)
        elif action == "folder_all":
            self.folder_filter = None
            self.route("accounts")
        elif action == "favourites_filter":
            self.favourites_only = not self.favourites_only
            self.route("accounts")
        elif action.startswith("folder_filter:"):
            self.folder_filter = action.split(":", 1)[1]
            self.route("accounts")
        elif action == "favourite":
            entries = list(self.entries)
            entry = dict(entries[self.entry_index])
            entry["favourite"] = not entry.get("favourite", False)
            entries[self.entry_index] = entry
            self.save_payload(entries=entries)
            self.route("detail")
        elif action == "folder_edit":
            self.state = "folder_edit"
            self.screen = Editor("Folder (ASCII)", value=self.entries[self.entry_index].get("folder", ""), limit=20)
        elif action == "lock":
            self.lock()
        elif action.startswith("entry:"):
            self.entry_index = int(action.split(":")[1])
            self.selections.pop("detail", None)
            self.route("detail")
        elif action in ("add", "edit"):
            self.start_edit(action == "edit")
        elif action == "cancel_edit":
            self.draft = None
            self.route("detail" if self.editing else "main")
        elif action == "save_entry":
            entries = list(self.entries)
            if self.editing:
                entries[self.entry_index] = dict(self.draft)
            else:
                entries.append(dict(self.draft))
            self.save_payload(entries=entries)
            self.draft = None
            self.notice("Entry saved", "SD write verified", target="accounts")
        elif action == "delete":
            self.menu("delete_confirm", "Delete credential?", [("Cancel", "detail"), ("Delete", "delete_now")])
            self.screen.selected = 0
        elif action == "delete_now":
            entries = list(self.entries)
            entries.pop(self.entry_index)
            self.save_payload(entries=entries)
            self.notice("Entry deleted", "SD write verified", target="accounts")
        elif action == "metadata":
            entry = self.entries[self.entry_index]
            self.notice(entry["site"], entry["username"] or "No username", "Password hidden", "detail")
        elif action.startswith("type:"):
            self.typing_mode = action.split(":")[1]
            if self.typing_config.enabled():
                self.start_typing()
            else:
                self.menu("type_confirm", "Custom sequence?" if self.typing_mode == "custom" else self.typing_mode + " + Enter?", [("Cancel", "detail"), ("Send to focused app", "send")])
                self.screen.selected = 0
        elif action == "send":
            self.start_typing()
        elif action == "instant_typing":
            if not self.unlocked:
                self.lock()
                return
            enabled = not self.typing_config.enabled()
            self.typing_config.save(enabled)
            self.notice("Instant typing: " + ("On" if enabled else "Off"),
                        "Local type skips ask" if enabled else "Local type asks first",
                        "Uses focused app", "typing")
        elif action == "browser_focus":
            if not self.unlocked:
                self.lock()
                return
            enabled = not self.browser_config.enabled()
            self.browser_config.save(enabled)
            self.notice("Firefox focus: " + ("On" if enabled else "Off"), "App + Firefox add-on" if enabled else "Username Tab Pass", "No Tab fallback" if enabled else "Then Enter", "typing")
        elif action == "update_pc":
            if not self.unlocked or self.companion is None:
                return
            if self.pairing.read() is None:
                self.notice("Pair a computer", "Settings > PC connection", target="detail")
                return
            entry = self.entries[self.entry_index]
            if any(ord(c) < 32 or ord(c) > 126 for c in entry["site"]):
                self.notice("Name needs ASCII", "Edit name on Pico", target="detail")
                return
            self.companion.open_update((self.entry_index, self.store.generation))
            self.remote_return = "entry_settings"
            self.state = "update_wait"
            self.screen = None
        elif action == "pair_pc":
            if not self.unlocked or self.companion is None or self.pairing.read() is not None:
                return
            self.companion.open_pairing()
            self.remote_return = "companion_settings"
            self.state = "pair_wait"
            self.screen = None
        elif action == "forget_pc":
            self.menu("forget_confirm", "Forget paired PC?", [("Cancel", "companion_settings"), ("Forget", "forget_pc_now")])
            self.screen.selected = 0
        elif action == "forget_pc_now":
            if not self.unlocked:
                self.lock()
                return
            if self.companion is not None:
                self.companion.cancel()
            self.pairing.forget()
            self.notice("Computer forgotten", "Pair again to save", target="companion_settings")
        elif action == "maintenance_sd":
            if not self.unlocked:
                self.lock()
                return
            enabled = not self.maintenance.enabled()
            try:
                self.maintenance.save(enabled)
            except Exception:
                self.notice("Setting not saved", "Check Pico storage", "Retry in Settings", "settings")
                return
            self.notice("SD access: " + ("On" if enabled else "Off"), "In maintenance only",
                        "PC can edit SD files" if enabled else "Pico files only", "settings")
        elif action.startswith("seconds:"):
            settings = dict(self.settings)
            settings["auto_lock_seconds"] = int(action.split(":")[1])
            self.save_payload(settings=settings)
            seconds = settings["auto_lock_seconds"]
            self.notice("Auto-lock saved", str(seconds) + " seconds" if seconds else "Off", target="security")
        elif action.startswith("layout:"):
            settings = dict(self.settings)
            settings["keyboard_layout"] = action.split(":")[1]
            self.save_payload(settings=settings)
            self.notice("Layout saved", settings["keyboard_layout"], "Test in scratch app", "typing")
        elif action == "recover":
            self.recovery = True
            self.route("unlock")
        elif action == "reset_cancel":
            if self.reset.pending():
                self.notice("Reset unfinished", "Vault stays locked", "Reboot to retry")
            else:
                self.route("security")
        else:
            self.route(action)

    def tick(self, now, movement, event):
        connected = self.hw.usb_connected()
        sensitive_import = self.import_entries is not None or self.state in ("restore_pin", "pin_current", "pin_new", "pin_confirm")
        if self.usb_was_connected and not connected and (self.unlocked or sensitive_import):
            if sensitive_import:
                self.clear_session()
                self.route("boot")
            else:
                self.lock()
            self.usb_was_connected = connected
            return
        self.usb_was_connected = connected
        if self.unlocked or sensitive_import:
            timeout = self.settings["auto_lock_seconds"]
            if timeout and now - self.last_activity >= timeout:
                if sensitive_import:
                    self.clear_session()
                    self.route("boot")
                else:
                    self.lock()
                return
        if movement or event or self.input.held_seconds(now):
            self.last_activity = now
        if self.state in ("remote_countdown", "remote_typing", "remote_focus"):
            if movement or event:
                self.companion.cancel()
                self.remote_ended()
            elif self.state == 'remote_focus':
                if now >= self.companion.pending['focus_until']:
                    self.companion.cancel()
                    self.remote_ended()
            elif self.state == "remote_countdown" and now >= self.remote_due:
                item = self.companion.pending
                if item is None or item["state"] != "countdown":
                    self.remote_ended()
                    return
                self.validate_selected(item["target"])
                if item.get("assisted"):
                    self.request_browser_focus("username")
                    return
                item["state"] = "typing"
                item["started"] = True
                if self.sender is None:
                    self.sender = Sender(self.hw.connect_keyboard())
                self.sender.start(self.remote_plan, now)
                self.remote_plan = None
                self.state = "remote_typing"
            elif self.state == "remote_typing" and self.sender.tick(now):
                item = self.companion.pending
                if item.get("assisted") and item.get("sent_phase") == "username":
                    self.request_browser_focus("password")
                    return
                self.companion.pending["state"] = "typed"
                self.notice("Sequence complete" if self.companion.pending.get("mode") == "custom" else "Typed + Enter", "Check focused app", target="main")
        elif self.state in ("update_wait", "remote_saving"):
            if event in ("click", "hold"):
                self.companion.cancel()
                target = self.remote_return or "main"
                self.remote_return = None
                self.route(target)
        elif self.state == "pair_wait":
            if event in ("click", "hold"):
                self.companion.cancel()
                self.remote_return = None
                self.route("companion_settings")
        elif self.state == "remote_confirm":
            if not self.remote_armed:
                if not self.input.pressed and not self.input.raw and event is None:
                    self.remote_armed = True
                return
            if self.remote_details is not None:
                if movement:
                    self.remote_option = (self.remote_option + movement) % 3
                if event == "click" and self.remote_option == 1:
                    self.remote_page = (self.remote_page + 1) % (len(self.remote_details) + 1)
                    return
                approve = self.remote_option == 2
            else:
                if movement:
                    self.remote_choice = not self.remote_choice
                approve = self.remote_choice
            if event in ("click", "hold"):
                self.companion.decide(approve and event == "click")
                if self.state == "remote_confirm":
                    item = self.companion.pending
                    result = item["state"] if item else "cancelled"
                    target = self.remote_return or "main"
                    self.remote_return = None
                    if item is not None and item["kind"] == "pair" and result == "rejected":
                        self.notice("Pairing rejected", "Turn to Approve", "Short click; retry", target="companion_settings")
                    else:
                        self.notice({"saved": "Entry saved", "paired": "Computer paired", "rejected": "Request rejected"}.get(result, "Not completed"),
                                    "SD write verified" if result == "saved" else "Return to app", target=target)
        elif self.state == "notice":
            if event in ("click", "hold"):
                self.route(self.notice_return)
        elif self.state == "delay":
            if now >= self.delay_until:
                self.route(self.delay_return)
            elif event == "hold":
                self.route("boot")
        elif self.state == "typing":
            if movement or event == "hold":
                self.sender.cancel()
                self.notice("Typing stopped", "Some text may remain", target="detail")
            elif not connected:
                self.lock()
            elif self.sender.tick(now):
                self.notice("Sequence complete" if self.typing_mode == "custom" else "Sent + Enter", "Check target app", target="detail")
        elif self.state == "reset_hold":
            if movement:
                self.action("reset_cancel")
            elif self.input.held_seconds(now) >= 3:
                self.full_reset()
            elif event == "click":
                self.action("reset_cancel")
        elif isinstance(self.screen, Editor):
            result = self.screen.handle(movement, event)
            if result == "done":
                self.editor_done()
                self.input.reset()
            elif result == "cancel":
                state = self.state
                self.pending_pin = ""
                self.import_entries = None
                if state == "restore_pin":
                    self.companion.cancel()
                    self.clear_transfer_editor()
                elif state in ("pin_current", "pin_new", "pin_confirm"):
                    self.route("security" if self.unlocked else "locked")
                elif state == "folder_edit":
                    self.route("detail")
                elif state == "edit_field":
                    self.action("cancel_edit")
                else:
                    self.recovery = False
                    self.route("boot")
        elif isinstance(self.screen, Menu):
            action = self.screen.handle(movement, event)
            self.selections[self.state] = self.screen.selected
            if action:
                self.action(action)

    def frame(self, now):
        if self.screen is not None:
            lines = self.screen.lines(width=getattr(self.hw.display, "columns", 20)) if isinstance(self.screen, Editor) else self.screen.lines()
        elif self.state == "update_wait":
            site = self.entries[self.entry_index]["site"]
            lines = ["Update from PC (60s)", site[:20], site[20:], "Send in app / Cancel"]
        elif self.state == "remote_saving":
            lines = ["Save approved", "Waiting for app", "Then save and verify", "Click to cancel"]
        elif self.state == "pair_wait":
            lines = ["Pair computer (60s)", "Click Pair in app", "Compare both codes", "Click to cancel"]
        elif self.state == "remote_confirm":
            if self.remote_details is not None:
                title = self.remote_title if self.remote_page == 0 else "Info " + str(self.remote_page) + "/" + str(len(self.remote_details))
                text = self.remote_text if self.remote_page == 0 else self.remote_details[self.remote_page - 1]
                options = [(">" if i == self.remote_option else "") + label for i, label in enumerate(("Reject", "Info", "OK"))]
                lines = [title, text[:20], text[20:40], " ".join(options)]
            else:
                lines = [self.remote_title, self.remote_text[:20], self.remote_text[20:40],
                         " Reject   >Approve" if self.remote_choice else ">Reject    Approve"]
        elif self.state == "remote_countdown":
            seconds = max(0, int(self.remote_due - now + .999))
            lines = ["Typing in " + str(seconds) + " seconds", self.remote_text[:20], self.remote_text[20:40], "Turn/click to stop"]
        elif self.state == "remote_focus":
            lines = ["Waiting for Firefox", "Confirm field focus", "Output paused", "Turn/click to stop"]
        elif self.state == "remote_typing":
            lines = ["Typing + Enter", self.remote_text[:20], self.remote_text[20:40], "Turn/click to stop"]
        elif self.state == "notice":
            lines = self.notice_lines
        elif self.state == "delay":
            lines = ["Please wait", str(max(0, int(self.delay_until - now) + 1)) + " seconds", "PIN still required", "Hold to cancel"]
        elif self.state == "typing":
            lines = [("Typing in " + str(max(0, int(self.local_due - now + .999))) + "s") if now < getattr(self, "local_due", 0) else "Typing sequence" if self.typing_mode == "custom" else "Typing + Enter", "To focused app", "Hold to stop", "Check target app"]
        elif self.state == "reset_hold":
            seconds = int(self.input.held_seconds(now))
            lines = ["ERASE ENTIRE SD CARD", "Deletes ALL SD files", "Hold 3 seconds: " + str(seconds), "Turn to cancel"]
        else:
            lines = ["Starting vault", "", "", ""]
        return lines

    def render(self, now):
        self.hw.display.show(self.frame(now))

    def handle_failure(self, exception):
        state = self.state
        item = self.companion.pending if self.companion is not None else None
        typing = state == "remote_confirm" and item is not None and item.get("kind") == "type"
        message = failure_notice(state, exception, typing=typing, reset=self.reset.pending())
        self.clear_session()
        self.notice(*message)

    def run(self):
        companion = StatusProtocol.for_usb(VERSION, self)
        self.companion = companion
        try:
            self.initialize()
        except Exception as exc:
            self.handle_failure(exc)
        while True:
            now = time.monotonic()
            movement, event = self.input.poll(now)
            try:
                self.tick(now, movement, event)
            except Exception as exc:
                self.handle_failure(exc)
            companion.poll(time.monotonic(), self.unlocked)
            self.render(time.monotonic())
            time.sleep(0.01)

    def entry_layout(self, entry):
        layout = entry.get("typing_layout", "default")
        return self.settings["keyboard_layout"] if layout == "default" else layout

    def begin_restore_pin(self):
        if time.monotonic() < self.delay_until:
            self.companion.cancel()
            self.notice("Wait before retry", "Backup PIN throttled", target="locked")
            return
        self.state = "restore_pin"
        self.screen = Editor("Backup PIN", limit=MAX_PIN, minimum=1, secret=True, pin=True)
        self.last_activity = time.monotonic()

    def clear_transfer_editor(self):
        if self.state in ("restore_pin", "remote_confirm"):
            self.pending_pin = ""
            self.screen = None
            self.route("main" if self.unlocked else "locked")
