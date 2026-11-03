from vault_app.crypto import random_bytes
from vault_app.settings import MAX_FIELD
from vault_app.hid import character_plan


class RandomSource:
    def __init__(self):
        self.pool = b""
        self.position = 0

    def below(self, size):
        if type(size) is not int or not 1 <= size <= 256:
            raise ValueError("RANDOM_SIZE")
        boundary = 256 - (256 % size)
        for _ in range(128):
            if self.position >= len(self.pool):
                self.pool = random_bytes(32)
                self.position = 0
            value = self.pool[self.position]
            self.position += 1
            if value < boundary:
                return value % size
        raise RuntimeError("RANDOM_SOURCE")


def supported_groups(groups, layout):
    if layout not in ("US", "DE"):
        raise ValueError("LAYOUT")
    supported = []
    for name, characters in groups:
        available = ""
        for character in characters:
            try:
                character_plan(character, layout)
            except ValueError:
                continue
            if character not in available:
                available += character
        if available:
            supported.append(available)
    if not supported:
        raise ValueError("RANDOM_GROUPS")
    return tuple(supported)


def generate(length, groups):
    if not groups or any(not isinstance(group, str) or not group for group in groups):
        raise ValueError("RANDOM_GROUPS")
    if type(length) is not int or not len(groups) <= length <= MAX_FIELD:
        raise ValueError("RANDOM_LENGTH")
    alphabet = ""
    for group in groups:
        for character in group:
            if character not in alphabet:
                alphabet += character
    if len(alphabet) > 256:
        raise ValueError("RANDOM_SIZE")
    source = RandomSource()
    for _ in range(1024):
        value = "".join(alphabet[source.below(len(alphabet))] for _ in range(length))
        if all(any(character in group for character in value) for group in groups):
            return value
    raise RuntimeError("RANDOM_SOURCE")
