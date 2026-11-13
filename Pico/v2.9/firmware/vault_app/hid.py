"""Preflight complete output, then send incrementally with Enter at the end.

USB usage IDs follow HID keyboard page 0x07; DE mapping is ISO German QWERTZ.
OS remapping, Caps Lock, input methods and application focus remain host concerns.
"""
SHIFT = 225
ALTGR = 230
ENTER = (40,)
TAB = (43,)


def character_plan(character, layout):
    if character == " ":
        return [(44,)]
    lower = character.lower()
    if "a" <= lower <= "z":
        if layout == "DE":
            lower = {"y": "z", "z": "y"}.get(lower, lower)
        usage = ord(lower) - ord("a") + 4
        return [(SHIFT, usage) if character.isupper() else (usage,)]
    if character in "1234567890":
        return [(30 + "1234567890".index(character),)]
    if layout == "US":
        plain = "-=[]\\;'/.,`"
        usages = (45, 46, 47, 48, 49, 51, 52, 56, 55, 54, 53)
        # Explicit shifted punctuation, independent of order above.
        shifted = {"!": 30, "@": 31, "#": 32, "$": 33, "%": 34, "^": 35,
                   "&": 36, "*": 37, "(": 38, ")": 39, "_": 45, "+": 46,
                   "{": 47, "}": 48, "|": 49, ":": 51, '"': 52, "<": 54,
                   ">": 55, "?": 56, "~": 53}
        if character in plain:
            return [(usages[plain.index(character)],)]
        if character in shifted:
            return [(SHIFT, shifted[character])]
    elif layout == "DE":
        plain = {"ß": 45, "ü": 47, "+": 48, "ö": 51, "ä": 52, "#": 50,
                 "<": 100, ",": 54, ".": 55, "-": 56}
        shifted = {"!": 30, '"': 31, "§": 32, "$": 33, "%": 34, "&": 35,
                   "/": 36, "(": 37, ")": 38, "=": 39, "?": 45, "Ü": 47,
                   "*": 48, "Ö": 51, "Ä": 52, "'": 50, ">": 100, ";": 54,
                   ":": 55, "_": 56, "°": 53}
        alternate = {"@": 20, "€": 8, "{": 36, "[": 37, "]": 38, "}": 39,
                     "\\": 45, "~": 48, "|": 100}
        if character in plain:
            return [(plain[character],)]
        if character in shifted:
            return [(SHIFT, shifted[character])]
        if character in alternate:
            return [(ALTGR, alternate[character])]
        # German dead keys need a space to emit a literal accent.
        if character == "^":
            return [(53,), (44,)]
        if character == "`":
            return [(SHIFT, 46), (44,)]
    raise ValueError("UNSUPPORTED_CHARACTER")


def plan_output(username, password, mode, layout):
    if layout not in ("US", "DE"):
        raise ValueError("LAYOUT")
    if mode == "username":
        fields = [username]
    elif mode == "password":
        fields = [password]
    elif mode == "both":
        fields = [username, password]
    else:
        raise ValueError("MODE")
    if any(not value for value in fields):
        raise ValueError("EMPTY_FIELD")
    plan = []
    for index, value in enumerate(fields):
        if index:
            plan.append(TAB)
        for character in value:
            plan.extend(character_plan(character, layout))
    plan.append(ENTER)
    return plan


class OutputPlan:
    def __init__(self, username, password, mode, layout, enter=True):
        if layout not in ('US', 'DE') or mode not in ('username', 'password', 'both'):
            raise ValueError('MODE')
        self.fields = (username, password) if mode == 'both' else (username,) if mode == 'username' else (password,)
        self.layout = layout
        self.enter = enter
        for field in self.fields:
            if not field:
                raise ValueError('EMPTY_FIELD')
            for character in field:
                character_plan(character, layout)

    def __iter__(self):
        for index, field in enumerate(self.fields):
            if index:
                yield TAB
            for character in field:
                for report in character_plan(character, self.layout):
                    yield report
        if self.enter:
            yield ENTER


class SequencePlan:
    def __init__(self, entry, layout):
        from vault_app.entry_options import validate_options, default_sequence
        validate_options(entry)
        if layout not in ('US', 'DE'):
            raise ValueError('LAYOUT')
        self.steps = tuple(entry.get('sequence', default_sequence(entry)))
        self.layout = layout
        self.fields = {'username': entry['username'], 'password': entry['password']}
        reports = 0
        for step in self.steps:
            if isinstance(step, dict):
                continue
            if step in self.fields:
                if not self.fields[step]:
                    raise ValueError('EMPTY_FIELD')
                for character in self.fields[step]:
                    reports += len(character_plan(character, layout))
            else:
                reports += 1
        if reports > 4096:
            raise ValueError('SEQUENCE_TOO_LONG')

    def __iter__(self):
        for step in self.steps:
            if isinstance(step, dict):
                yield ('wait', step['wait'])
            elif step == 'shift_tab':
                yield (SHIFT, 43)
            elif step == 'tab':
                yield TAB
            elif step == 'enter':
                yield ENTER
            else:
                for character in self.fields[step]:
                    for report in character_plan(character, self.layout):
                        yield report


class Sender:
    def __init__(self, keyboard):
        self.keyboard = keyboard
        self.plan = []
        self.iterator = None
        self.current = None
        self.index = 0
        self.waiting = False
        self.next_at = 0

    @property
    def busy(self):
        return self.current is not None

    def start(self, plan, now):
        self.cancel()
        self.plan = plan
        self.iterator = iter(plan)
        self.advance()
        self.index = 0
        self.next_at = now

    def advance(self):
        try:
            self.current = next(self.iterator)
        except StopIteration:
            self.current = None

    def cancel(self):
        self.waiting = False
        self.plan = []
        self.iterator = None
        self.current = None
        self.index = 0
        self.keyboard.release_all()

    def tick(self, now):
        if not self.busy or now < self.next_at:
            return False
        if self.waiting:
            self.waiting = False
            self.advance()
            if self.current is None:
                self.cancel()
                return True
        if self.current[0] == 'wait':
            self.waiting = True
            self.next_at = now + self.current[1]
            return False
        try:
            self.keyboard.send(*self.current)
        finally:
            self.keyboard.release_all()
        self.index += 1
        self.next_at = now + 0.025
        self.advance()
        if self.current is None:
            self.cancel()
            return True
        return False
