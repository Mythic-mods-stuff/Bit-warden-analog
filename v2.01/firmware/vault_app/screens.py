"""Display-independent screen models; no hardware or vault access."""


class Menu:
    def __init__(self, title, items, selected=0):
        self.title = title
        self.items = items  # [(label, action)]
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

    def __init__(self, title, value="", limit=64, minimum=0, secret=False, pin=False):
        self.title, self.value = title, value
        self.limit, self.minimum, self.secret, self.pin = limit, minimum, secret, pin
        self.group = "123" if pin else None
        self.choice = 0
        self.notice = ""

    def options(self):
        if self.pin:
            return list("0123456789") + ["Delete", "Done"]
        if self.group is None:
            return [name for name, chars in self.GROUPS] + ["Delete", "Done"]
        for name, chars in self.GROUPS:
            if name == self.group:
                return list(chars) + ["Groups", "Delete", "Done"]
        raise ValueError("EDITOR_GROUP")

    def handle(self, movement, event):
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
            elif not self.pin and self.group is None:
                self.group, self.choice = candidate, 0
            elif len(self.value) < self.limit:
                self.value += candidate
            else:
                self.notice = "Limit: " + str(self.limit)
        return None

    def lines(self):
        shown = "*" * len(self.value) if self.secret else self.value
        return [self.title, shown[-20:], "Select: " + self.options()[self.choice],
                self.notice or "Click=use Hold=back"]
