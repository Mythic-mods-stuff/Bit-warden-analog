import time
from vault_app.generator import generate, supported_groups
from vault_app.settings import MAX_FIELD


class Menu:
    def __init__(self, title, items, selected=0):
        self.title = title
        self.items = items
        self.selected = selected % len(items)

    def handle(self, movement, event):
        if event == "hold":
            return "back"
        if movement:
            self.selected = (self.selected + movement) % len(self.items)
        elif event == "click":
            return self.items[self.selected][1]
        return None

    def lines(self):
        start = (self.selected // 2) * 2
        rows = [self.title]
        for index in range(start, start + 2):
            rows.append((">" if index == self.selected else " ") + self.items[index][0] if index < len(self.items) else "")
        return rows + ["Click=OK Hold=Back"]


class Editor:
    GROUPS = (
        ("abc", "abcdefghijklmnopqrstuvwxyz"),
        ("ABC", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"),
        ("123", "0123456789"),
        ("Symbols", " ._-@!#$%&*+=?/:;()[]{}<>\\|\"'~^`,"),
        ("German", "äöüÄÖÜß€§°"),
    )

    def __init__(self, title, value="", limit=MAX_FIELD, minimum=0, secret=False, pin=False,
                 allow_random=False, layout="US"):
        self.title, self.value = title, value
        self.limit, self.minimum, self.secret, self.pin = limit, minimum, secret, pin
        self.group = "123" if pin else None
        self.choice = 0
        self.notice = ""
        self.allow_random = allow_random and not pin
        self.layout = layout
        self.random_length = None
        self.random_groups = None
        self.length_turned_at = None
        self.length_direction = 0

    def options(self):
        if self.pin:
            return list("0123456789") + ["Delete", "Done"]
        if self.group is None:
            return [name for name, chars in self.GROUPS] + (["Random"] if self.allow_random else []) + ["Delete", "Done"]
        for name, chars in self.GROUPS:
            if name == self.group:
                return list(chars) + ["Groups", "Delete", "Done"]
        raise ValueError("EDITOR_GROUP")

    def handle(self, movement, event):
        if self.random_length is not None:
            if event == "hold":
                self.random_length = None
                self.random_groups = None
                self.notice = "Generation cancelled"
            elif movement:
                now = time.monotonic()
                direction = 1 if movement > 0 else -1
                quick = self.length_turned_at is not None and 0 <= now - self.length_turned_at < 0.12 and direction == self.length_direction
                self.random_length = max(len(self.random_groups), min(self.limit, self.random_length + movement * (8 if quick else 1)))
                self.length_turned_at = now
                self.length_direction = direction
            elif event == "click":
                try:
                    value = generate(self.random_length, self.random_groups)
                except Exception:
                    self.notice = "Random failed: retry"
                else:
                    self.value = value
                    self.notice = "Generated " + str(len(value)) + " chars"
                self.random_length = None
                self.random_groups = None
            return None
        options = self.options()
        if event == "hold":
            self.value = ""
            return "cancel"
        if movement:
            self.choice = (self.choice + movement) % len(options)
            self.notice = ""
        elif event == "click":
            candidate = options[self.choice]
            if candidate == "Done":
                if len(self.value) >= self.minimum:
                    return "done"
                self.notice = "Need " + str(self.minimum) + ("+ digits" if self.pin else "+ chars")
            elif candidate == "Delete":
                self.value = self.value[:-1]
            elif candidate == "Groups":
                self.group, self.choice = None, 0
            elif candidate == "Random":
                try:
                    groups = supported_groups(self.GROUPS, self.layout)
                    if self.limit < len(groups):
                        raise ValueError("RANDOM_LENGTH")
                    self.length_turned_at = None
                    self.length_direction = 0
                    self.random_groups = groups
                    self.random_length = min(self.limit, max(10, len(groups)))
                    self.notice = ""
                except Exception:
                    self.notice = "Random unavailable"
            elif not self.pin and self.group is None:
                self.group, self.choice = candidate, 0
            elif len(self.value) < self.limit:
                self.value += candidate
            else:
                self.notice = "Limit: " + str(self.limit)
        return None

    def lines(self, width=20):
        if self.random_length is not None:
            return ["Random length", "Characters: " + str(self.random_length),
                    "Fast turn: +8 / -8",
                    "Click=OK Hold=Back"]
        shown = "*" * min(width, len(self.value)) if self.secret else self.value[-width:]
        title = self.title if self.pin else self.title + " " + str(len(self.value)) + "/" + str(self.limit)
        return [title, shown, "Select: " + self.options()[self.choice],
                self.notice or "Click=use Hold=back"]
