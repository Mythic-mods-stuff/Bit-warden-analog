import time
from vault_app.crypto import random_bytes, hex_encode
from vault_app.pairing import valid_hex
from vault_app.entry_options import default_sequence, step_label

SCHEMAS = {
    'catalog_start': set(),
    'catalog_get': {'catalog', 'index'},
    'entry_update': {'catalog', 'target', 'changes'},
    'entry_delete': {'catalog', 'target'},
    'entry_type': {'catalog', 'target', 'mode', 'delay'},
    'entry_poll': set(),
    'entry_cancel': set(),
    'entry_focus': {'ticket', 'phase'},
}


class Management:
    def __init__(self, protocol):
        self.protocol = protocol
        self.catalog = None

    def clear(self):
        self.catalog = None

    def valid_catalog(self, identifier):
        app = self.protocol.controller
        catalog = self.catalog
        if not valid_hex(identifier, 32) or catalog is None or identifier != catalog['id'] or catalog['generation'] != app.store.generation:
            raise ValueError('STALE_TARGET')
        return catalog

    def handle(self, operation):
        app = self.protocol.controller
        kind = operation['op']
        if kind == 'catalog_start':
            self.catalog = {'id': hex_encode(random_bytes(16)), 'generation': app.store.generation,
                            'targets': [hex_encode(random_bytes(16)) for _ in app.entries]}
            return {'state': 'catalog', 'catalog': self.catalog['id'], 'count': len(app.entries)}
        if kind == 'catalog_get':
            catalog = self.valid_catalog(operation['catalog'])
            index = operation['index']
            if type(index) is not int or not 0 <= index < len(catalog['targets']):
                raise ValueError('BAD_REQUEST')
            entry = app.entries[index]
            result = {'state': 'entry', 'catalog': catalog['id'], 'index': index,
                    'target': catalog['targets'][index], 'site': hex_encode(entry['site'].encode('utf-8')),
                    'username': hex_encode(entry['username'].encode('utf-8'))}
            if self.protocol.extended:
                result.update(folder=entry.get('folder', ''), favourite=entry.get('favourite', False), sequence=entry.get('sequence', default_sequence(entry)))
            if self.protocol.v29:
                result.update(typing_layout=entry.get('typing_layout', 'default'), typing_delay=entry.get('typing_delay'))
            return result
        item = self.protocol.pending
        if kind == 'entry_focus':
            if item is None or item['kind'] != 'type' or item['operation'] != operation['operation'] or not item.get('assisted'):
                raise ValueError('NOT_FOUND')
            app.confirm_browser_focus(operation['ticket'], operation['phase'])
            return {'state': item['state']}
        if kind in ('entry_poll', 'entry_cancel'):
            if item is None or item['kind'] not in ('manage_update', 'delete', 'type') or item['operation'] != operation['operation']:
                raise ValueError('NOT_FOUND')
            if kind == 'entry_cancel' and item['state'] in ('pending', 'saving', 'countdown', 'typing', 'focus'):
                self.protocol.cancel()
                app.remote_ended()
            result = {'state': item['state']}
            if item['state'] == 'countdown':
                result['remaining'] = max(0, min(30, int(app.remote_due - time.monotonic() + .999)))
            if item['state'] == 'focus':
                entry = app.entries[item['target'][0]]
                result.update({'phase': item['focus_phase'], 'ticket': item['focus_ticket'], 'username_length': len(entry['username']), 'password_length': len(entry['password'])})
            return result
        if item is not None and item['kind'] in ('manage_update', 'delete', 'type') and item['operation'] == operation['operation']:
            if operation['catalog'] != item['catalog'] or operation['target'] != item['token'] or kind != item['request']:
                raise ValueError('STALE_TARGET')
            return {'state': item['state']}
        available_notice = app.state == 'notice' and getattr(app, 'notice_return', None) == 'main'
        if app.state not in ('main', 'accounts', 'detail') and not available_notice:
            raise ValueError('BUSY')
        catalog = self.valid_catalog(operation['catalog'])
        if not valid_hex(operation['target'], 32) or operation['target'] not in catalog['targets']:
            raise ValueError('STALE_TARGET')
        target = (catalog['targets'].index(operation['target']), catalog['generation'])
        entry = app.validate_selected(target, selected=False)
        pending = {'kind': 'delete', 'request': kind, 'operation': operation['operation'],
                   'catalog': catalog['id'], 'token': operation['target'], 'target': target,
                   'state': 'pending', 'expires': time.monotonic() + 60}
        title = 'DELETE entry?'
        if kind == 'entry_update':
            app.validate_update(operation['changes'], target, selected=False)
            pending['kind'] = 'manage_update'
            pending['changes'] = dict(operation['changes'])
            title = 'Update entry options' if set(operation['changes']) - {'username', 'password'} else 'Update user+password' if len(operation['changes']) == 2 else 'Update ' + ('username' if 'username' in operation['changes'] else 'password')
        elif kind == 'entry_type':
            mode, delay = operation['mode'], operation['delay']
            if self.protocol.v29 and entry.get('typing_delay') is not None:
                delay = entry['typing_delay']
            if mode not in ('username', 'password', 'both', 'custom') or type(delay) is not int or not 0 <= delay <= 30:
                raise ValueError('BAD_REQUEST')
            if mode == 'custom' and (not self.protocol.extended or app.browser_config.enabled()):
                raise ValueError('SEQUENCE_FOCUS')
            app.typing_plan(target, mode)
            pending.update({'kind': 'type', 'mode': mode, 'delay': delay, 'assisted': mode == 'both' and app.browser_config.enabled()})
            title = {'username': 'Username + Enter', 'password': 'Password + Enter', 'both': 'User+Tab+Pass+Enter', 'custom': 'Custom sequence'}[mode]
        app.entry_index = target[0]
        self.protocol.pending = pending
        app.show_remote(title, entry['site'])
        detail = str(pending.get('delay', '')) + 's after approval; ' + app.entry_layout(entry) if kind == 'entry_type' else ''
        if kind == 'entry_type' and pending['mode'] == 'custom':
            detail += ' ' + ' > '.join(step_label(step) for step in entry.get('sequence', default_sequence(entry)))
        if kind == 'entry_update' and set(operation['changes']) - {'username', 'password'}:
            changed = dict(entry)
            changed.update(operation['changes'])
            detail = 'Folder: ' + (changed.get('folder', '') or 'Unfiled') + ' Favourite: ' + str(changed.get('favourite', False)) + ' Layout: ' + changed.get('typing_layout', 'default') + ' Delay: ' + str(changed.get('typing_delay', 'default')) + ' Sequence: ' + ' > '.join(step_label(step) for step in changed.get('sequence', default_sequence(changed)))
        app.review_username(entry['username'], detail)
        return {'state': 'pending'}
