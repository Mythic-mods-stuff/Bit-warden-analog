import json
import time
from vault_app import crypto
from vault_app.storage import LIMIT

SCHEMAS = {'backup_begin': set(), 'backup_poll': set(), 'backup_get': {'offset'},
           'restore_begin': {'size'}, 'restore_chunk': {'offset', 'data'},
           'restore_commit': set(), 'restore_poll': set(), 'transfer_cancel': set()}
CHUNK = 384


class Transfer:
    def __init__(self, protocol):
        self.protocol = protocol

    def handle(self, operation):
        app = self.protocol.controller
        kind = operation['op']
        item = self.protocol.pending
        if kind in ('backup_begin', 'restore_begin'):
            if item is not None and item.get('state') in ('pending', 'receiving', 'pin', 'saving', 'countdown', 'typing', 'focus'):
                raise ValueError('BUSY')
            if app.state not in ('main', 'locked', 'welcome') and not (app.state == 'notice' and getattr(app, 'notice_return', '') in ('main', 'boot')):
                raise ValueError('BUSY')
            if kind == 'backup_begin' and not app.unlocked:
                raise ValueError('LOCKED')
            if kind == 'restore_begin':
                size = operation['size']
                if type(size) is not int or not 1 <= size <= LIMIT:
                    raise ValueError('BACKUP_INVALID')
                self.protocol.pending = {'kind': 'restore', 'state': 'receiving', 'operation': operation['operation'], 'expires': time.monotonic() + 240, 'size': size, 'data': ''}
                return {'state': 'receiving'}
            self.protocol.pending = {'kind': 'backup', 'state': 'pending', 'operation': operation['operation'], 'expires': time.monotonic() + 120}
            app.show_remote('Export encrypted?', 'Ciphertext backup')
            return {'state': 'pending'}
        if item is None or item.get('kind') not in ('backup', 'restore') or item['operation'] != operation['operation']:
            raise ValueError('NOT_FOUND')
        if (kind.startswith('backup_') and item['kind'] != 'backup') or (kind.startswith('restore_') and item['kind'] != 'restore'):
            raise ValueError('BAD_REQUEST')
        if kind == 'transfer_cancel':
            self.protocol.cancel()
            app.clear_transfer_editor()
            return {'state': item['state']}
        if kind == 'restore_chunk':
            data, offset = operation['data'], operation['offset']
            if item['state'] != 'receiving' or type(offset) is not int or offset != len(item['data']) or not isinstance(data, str) or not 1 <= len(data) <= CHUNK or any(ord(c) > 127 for c in data) or offset + len(data) > item['size']:
                raise ValueError('BACKUP_INVALID')
            item['data'] += data
            return {'state': 'receiving'}
        if kind == 'restore_commit':
            if item['state'] != 'receiving' or len(item['data']) != item['size']:
                raise ValueError('BACKUP_INVALID')
            blob = crypto.check_header(json.loads(item['data']))
            if blob['iterations'] != 4000:
                raise ValueError('BACKUP_INVALID')
            item['state'] = 'pending'
            app.show_remote('REPLACE vault?', 'Backup PIN on Pico')
            return {'state': 'pending'}
        if kind == 'backup_get':
            offset = operation['offset']
            if item['state'] != 'ready' or type(offset) is not int or not 0 <= offset < len(item['data']):
                raise ValueError('BAD_REQUEST')
            return {'state': 'chunk', 'offset': offset, 'data': item['data'][offset:offset + CHUNK], 'size': len(item['data'])}
        if kind not in ('backup_poll', 'restore_poll'):
            raise ValueError('BAD_REQUEST')
        result = {'state': item['state']}
        if item['state'] == 'ready':
            result['size'] = len(item['data'])
        return result

    def decide(self, approve):
        item = self.protocol.pending
        if not approve:
            item['state'] = 'rejected'
            item.pop('data', None)
            return
        app = self.protocol.controller
        if item['kind'] == 'backup':
            if not app.unlocked:
                raise ValueError('LOCKED')
            item['data'] = json.dumps(app.store.export_snapshot(app.keys))
            item['state'] = 'ready'
            app.notice('Backup approved', 'Return to companion', target='main')
        else:
            item['state'] = 'pin'
            app.begin_restore_pin()
