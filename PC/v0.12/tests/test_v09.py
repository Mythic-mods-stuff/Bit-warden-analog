import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import test_saving as saving
from vault_app import crypto
from vault_app.auth import Attempts
from vault_app.storage import Store
from vault_companion import backups
from vault_companion.protocol import ResponseTimeout
from vault_companion.updater import FirmwareUpdate


class TransferIntegration(unittest.TestCase):
    setUp = saving.SavingTests.setUp

    def connected(self):
        bridge, connection, session = saving.SavingTests.connect(self)
        bridge.protocol.firmware = '2.9'
        bridge.protocol.extended = True
        bridge.protocol.v29 = True
        bridge.app.attempts = Attempts(str(self.root))
        session.request('hello')
        bridge.app.action('pair_pc')
        connection.operation(session, 'pair', None)
        bridge.app.route('main')
        connection.operation(session, 'save', saving.ENTRY)
        bridge.app.route('main')
        return bridge, connection, session

    def backup(self, bridge):
        path = self.root / 'backup.json'
        backups.write(path, json.dumps(bridge.app.store.export_snapshot(bridge.app.keys)))
        return path

    def test_backup_is_approved_ciphertext_only_and_file_private(self):
        bridge, connection, session = self.connected()
        path = self.root / 'backup.json'
        connection.operation(session, 'backup', {'path': str(path)})
        self.assertEqual(self.events[-1], {'kind': 'transfer_done', 'operation': 'backup', 'state': 'saved'})
        raw = backups.read(path)
        self.assertNotIn(saving.ENTRY['password'], raw)
        self.assertNotIn(saving.ENTRY['username'], raw)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        blob = json.loads(raw)
        self.assertEqual(crypto.unseal(blob, crypto.unlock_keys(blob, '123456'))['entries'], [saving.ENTRY])
        self.assertNotIn(saving.ENTRY['password'], str(self.events))

    def test_rejected_export_creates_no_file(self):
        bridge, connection, session = self.connected()
        bridge.approve = False
        path = self.root / 'backup.json'
        connection.operation(session, 'backup', {'path': str(path)})
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertFalse(path.exists())

    def restore(self, bridge, connection, session, pin='123456', tamper=False, empty=False):
        path = self.backup(bridge)
        if tamper:
            blob = json.loads(path.read_text())
            blob['tag'] = '00'*32
            backups.write(path, json.dumps(blob))
        if empty:
            bridge.app.lock()
            bridge.app.store = Store(str(self.root / 'new-sd'))
            bridge.unlocked = False
        else:
            bridge.app.save_payload(entries=[dict(saving.ENTRY, password='Different!')])
            bridge.app.route('main')
        original = bridge.read
        def read(size):
            data = original(size)
            if bridge.app.state == 'restore_pin':
                bridge.app.screen.value = pin
                bridge.app.editor_done()
            return data
        bridge.read = read
        connection.operation(session, 'restore', {'path': str(path)})

    def test_restore_requires_pico_pin_replaces_entries_and_locks(self):
        bridge, connection, session = self.connected()
        self.restore(bridge, connection, session)
        self.assertEqual(self.events[-1]['state'], 'saved')
        self.assertFalse(bridge.app.unlocked)
        self.assertIsNone(bridge.app.keys)
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'], [saving.ENTRY])
        self.assertFalse(connection.outcomes.required('TEST'))
        self.assertNotIn(saving.ENTRY['password'], str(self.events))

    def test_restore_to_empty_replacement_card_works_with_existing_pairing(self):
        bridge, connection, session = self.connected()
        self.restore(bridge, connection, session, empty=True)
        self.assertEqual(self.events[-1]['state'], 'saved')
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'], [saving.ENTRY])

    def test_wrong_pin_never_replaces_current_entries(self):
        bridge, connection, session = self.connected()
        self.restore(bridge, connection, session, pin='111111')
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'][0]['password'], 'Different!')
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_bad_mac_never_replaces_current_entries(self):
        bridge, connection, session = self.connected()
        self.restore(bridge, connection, session, tamper=True)
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'][0]['password'], 'Different!')
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_rejected_restore_never_writes(self):
        bridge, connection, session = self.connected()
        path = self.backup(bridge)
        before = bridge.app.store.generation
        bridge.approve = False
        connection.operation(session, 'restore', {'path': str(path)})
        self.assertEqual(self.events[-1]['state'], 'rejected')
        self.assertEqual(bridge.app.store.generation, before)
        self.assertFalse(connection.outcomes.required('TEST'))

    def test_lost_restore_reply_keeps_marker_without_retry(self):
        bridge, connection, session = self.connected()
        path = self.backup(bridge)
        original = session.authenticated
        calls = []
        def lose(operation):
            result = original(operation)
            if operation['op'] == 'restore_commit':
                calls.append(operation['op'])
                raise ResponseTimeout()
            return result
        session.authenticated = lose
        with self.assertRaises(ResponseTimeout):
            connection.operation(session, 'restore', {'path': str(path)})
        self.assertEqual(calls, ['restore_commit'])
        self.assertTrue(connection.outcomes.required('TEST'))
        self.assertEqual(session.timeout, 4)

    def test_cancel_after_completed_restore_reports_saved(self):
        bridge, connection, session = self.connected()
        self.restore(bridge, connection, session)
        operation = bridge.protocol.pending['operation']
        result = session.authenticated({'op': 'transfer_cancel', 'operation': operation})
        self.assertEqual(result['state'], 'saved')
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'], [saving.ENTRY])

    def test_expired_restore_pin_prompt_discards_transfer(self):
        bridge, connection, session = self.connected()
        raw = backups.read(self.backup(bridge))
        operation = 'de'*16
        session.authenticated({'op': 'restore_begin', 'operation': operation, 'size': len(raw)})
        for offset in range(0, len(raw), 384):
            session.authenticated({'op': 'restore_chunk', 'operation': operation, 'offset': offset, 'data': raw[offset:offset + 384]})
        session.authenticated({'op': 'restore_commit', 'operation': operation})
        self.assertEqual(bridge.app.state, 'restore_pin')
        bridge.protocol.pending['expires'] = 0
        bridge.protocol.expire()
        self.assertIsNone(bridge.protocol.pending)
        self.assertNotEqual(bridge.app.state, 'restore_pin')
        self.assertEqual(bridge.app.store.open('123456')[0]['entries'], [saving.ENTRY])

    def test_profile_catalog_and_effective_delay(self):
        bridge, connection, session = self.connected()
        bridge.app.save_payload(entries=[dict(saving.ENTRY, typing_delay=0, typing_layout='DE', sequence=['username', {'wait': 1}, 'shift_tab', 'password'])])
        bridge.app.route('main')
        connection.load_catalog(session)
        entry = self.events[-1]['entries'][0]
        self.assertEqual(entry['typing_layout'], 'DE')
        self.assertEqual(entry['typing_delay'], 0)
        session.authenticated({'op': 'entry_type', 'operation': 'ab'*16, 'catalog': entry['catalog'], 'target': entry['target'], 'mode': 'custom', 'delay': 20})
        self.assertEqual(bridge.protocol.pending['delay'], 0)


class PackageTests(unittest.TestCase):
    def archive(self, root, entries):
        path = root / 'firmware.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            for name, contents in entries.items():
                archive.writestr(name, contents)
        return path

    def test_updater_uses_bundled_script_and_explicit_dry_run(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = self.archive(Path(directory), {'Bit-warden-analog/Pico/v2.9/firmware/boot.py': 'boot', 'Bit-warden-analog/Pico/v2.9/firmware/code.py': 'code', 'Bit-warden-analog/Pico/v2.9/update.sh': 'untrusted zip script'})
            job = FirmwareUpdate(archive, '/test/CIRCUITPY')
            self.addCleanup(job.close)
            self.assertNotIn('untrusted zip script', (job.release / 'update.sh').read_text())
            with patch('vault_companion.updater.subprocess.run') as run:
                run.return_value.returncode = 0
                run.return_value.stdout = 'verified'
                job.run(False)
                self.assertIn('--dry-run', run.call_args.args[0])
                job.run(True)
                self.assertNotIn('--dry-run', run.call_args.args[0])
                self.assertIn('/test/CIRCUITPY', run.call_args.args[0])

    def test_updater_rejects_traversal_and_ambiguous_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for extra in ({'../escape': 'bad'}, {'Other/firmware/boot.py': 'boot'}):
                archive = self.archive(root, dict({'Pico/v2.9/firmware/boot.py': 'boot', 'Pico/v2.9/firmware/code.py': 'code'}, **extra))
                with self.assertRaises(ValueError):
                    FirmwareUpdate(archive, '/test')

    def test_backup_rejects_plaintext_and_oversized_input(self):
        unsupported = json.dumps({'version': 2, 'generation': 1, 'iterations': 100000, 'salt': '00'*16, 'verifier': '00'*32, 'nonce': '00'*16, 'tag': '00'*32, 'ciphertext': '00'})
        for raw in ('{"password":"dummy"}', 'x'*25000, '[]', unsupported):
            with self.assertRaises(ValueError):
                backups.validate(raw)
