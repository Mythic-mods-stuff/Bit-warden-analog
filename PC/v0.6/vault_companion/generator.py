import secrets
import string

MAX_FIELD = 512

GROUPS = {
    'lower': string.ascii_lowercase,
    'upper': string.ascii_uppercase,
    'digits': string.digits,
    'symbols': " ._-@!#$%&*+=?/:;()[]{}<>\\|\"'~^`,",
    'german': 'äöüÄÖÜß€§°',
}


def generate(length, selected, layout):
    if layout not in ('US', 'DE'):
        raise ValueError('Unknown keyboard layout')
    if not isinstance(selected, list) or any(not isinstance(name, str) or name not in GROUPS for name in selected) or len(set(selected)) != len(selected):
        raise ValueError('Choose character groups')
    groups = [GROUPS[name] for name in selected if name != 'german' or layout == 'DE']
    if not groups:
        raise ValueError('Choose at least one group supported by this layout')
    if type(length) is not int or not len(groups) <= length <= MAX_FIELD:
        raise ValueError('Length must cover every group and be at most 512')
    alphabet = ''.join(dict.fromkeys(''.join(groups)))
    for _ in range(1024):
        try:
            value = ''.join(secrets.choice(alphabet) for _ in range(length))
        except Exception:
            raise RuntimeError('Generation failed; retry') from None
        if all(any(c in group for c in value) for group in groups):
            return value
    raise RuntimeError('Generation failed; retry')
