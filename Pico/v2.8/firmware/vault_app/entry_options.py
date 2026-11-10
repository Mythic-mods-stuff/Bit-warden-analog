TOKENS = ('username', 'password', 'tab', 'enter')


def default_sequence(entry):
    return ['username', 'tab', 'password', 'enter'] if entry['username'] else ['password', 'enter']


def validate_options(entry):
    folder = entry.get('folder', '')
    if not isinstance(folder, str) or len(folder) > 20 or folder != folder.strip() or any(not 32 <= ord(c) <= 126 for c in folder):
        raise ValueError('ENTRY_OPTIONS')
    if type(entry.get('favourite', False)) is not bool:
        raise ValueError('ENTRY_OPTIONS')
    if 'sequence' in entry:
        sequence = entry['sequence']
        if not isinstance(sequence, list) or not 1 <= len(sequence) <= 12 or any(not isinstance(step, str) or step not in TOKENS for step in sequence) or not any(step in ('username', 'password') for step in sequence):
            raise ValueError('ENTRY_OPTIONS')
    return entry
