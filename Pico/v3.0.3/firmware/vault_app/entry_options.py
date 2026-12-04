TOKENS = ('username', 'password', 'tab', 'enter', 'shift_tab')


def default_sequence(entry):
    return ['username', 'tab', 'password', 'enter'] if entry['username'] else ['password', 'enter']


def step_label(step):
    return 'wait:' + str(step['wait']) if isinstance(step, dict) else step


def validate_options(entry):
    folder = entry.get('folder', '')
    if not isinstance(folder, str) or len(folder) > 20 or folder != folder.strip() or any(not 32 <= ord(c) <= 126 for c in folder):
        raise ValueError('ENTRY_OPTIONS')
    if type(entry.get('favourite', False)) is not bool:
        raise ValueError('ENTRY_OPTIONS')
    if entry.get('typing_delay') is not None and (type(entry['typing_delay']) is not int or not 0 <= entry['typing_delay'] <= 30):
        raise ValueError('ENTRY_OPTIONS')
    if entry.get('typing_layout', 'default') not in ('default', 'US', 'DE'):
        raise ValueError('ENTRY_OPTIONS')
    if 'sequence' in entry:
        steps = entry['sequence']
        if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
            raise ValueError('ENTRY_OPTIONS')
        waits = 0
        fields = False
        for step in steps:
            if isinstance(step, dict):
                if set(step) != {'wait'} or type(step['wait']) is not int or not 1 <= step['wait'] <= 30:
                    raise ValueError('ENTRY_OPTIONS')
                waits += step['wait']
            elif isinstance(step, str) and step in TOKENS:
                fields = fields or step in ('username', 'password')
            else:
                raise ValueError('ENTRY_OPTIONS')
        if not fields or waits > 60:
            raise ValueError('ENTRY_OPTIONS')
    return entry
