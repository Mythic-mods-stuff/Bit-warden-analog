"""Host tests use temporary directories and a cryptography-backed aesio adapter.

They never import code.py, boot.py, or board_config and never access /sd, serial,
CIRCUITPY, a real SD card, or any other block device.
"""
import hashlib
import hmac
import json
from pathlib import Path
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


class HostAES:
    def __init__(self, key, mode, IV):
        self.key, self.iv = key, IV

    def encrypt_into(self, source, destination):
        encryptor = Cipher(algorithms.AES(self.key), modes.CTR(self.iv)).encryptor()
        destination[:] = encryptor.update(bytes(source)) + encryptor.finalize()

    def decrypt_into(self, source, destination):
        decryptor = Cipher(algorithms.AES(self.key), modes.CTR(self.iv)).decryptor()
        destination[:] = decryptor.update(bytes(source)) + decryptor.finalize()


sys.modules['aesio'] = types.SimpleNamespace(AES=HostAES, MODE_CTR=1)
from vault_app import crypto
from vault_app.app import App
from vault_app.auth import Attempts
from vault_app.hid import Sender, plan_output, character_plan
from vault_app.input import Input
from vault_app.maintenance import MaintenanceConfig
from vault_app.reset import Reset
from vault_app.pairing import Pairing
from vault_app.browser_config import BrowserConfig
from vault_app.typing_config import TypingConfig
from vault_app.screens import Editor
from vault_app.settings import DEFAULT_SETTINGS
from vault_app.storage import Store, read_json

DUMMY = [{"site": "Example", "username": "dummy-user", "password": "dummy-pass!"}]
PAYLOAD = {"entries": DUMMY, "settings": dict(DEFAULT_SETTINGS)}


class Keyboard:
    def __init__(self):
        self.reports = []
        self.releases = 0

    def send(self, *keys):
        self.reports.append(keys)

    def release_all(self):
        self.releases += 1


class Hardware:
    def __init__(self, sd_root=None):
        self.encoder = types.SimpleNamespace(position=0)
        self.button = types.SimpleNamespace(value=True)
        self.keyboard = Keyboard()
        self.connected = True
        self.display = types.SimpleNamespace(show=lambda lines: None)
        self.sd_root = sd_root
        self.formats = 0
        self.fail_format = False

    def usb_connected(self):
        return self.connected

    def connect_keyboard(self):
        return self.keyboard

    def format_sd(self):
        self.formats += 1
        if self.fail_format:
            raise OSError("injected format failure")
        for path in self.sd_root.iterdir():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()


class CryptoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.material, cls.keys = crypto.new_material('012345')

    def test_hmac_and_pbkdf2_match_reference(self):
        for key in (b'', b'key', b'x' * 100):
            self.assertEqual(crypto.hmac_sha256(key, b'dummy'), hmac.digest(key, b'dummy', 'sha256'))
        for iterations, length in ((1, 32), (2, 64), (4000, 64)):
            self.assertEqual(crypto.pbkdf2_sha256(b'012345', b'salt', iterations, length),
                             hashlib.pbkdf2_hmac('sha256', b'012345', b'salt', iterations, length))

    def test_round_trip_and_fresh_nonce(self):
        a = crypto.seal(PAYLOAD, self.material, self.keys, 1)
        b = crypto.seal(PAYLOAD, self.material, self.keys, 2)
        self.assertEqual(crypto.unseal(a, self.keys), PAYLOAD)
        self.assertNotEqual(a['nonce'], b['nonce'])
        self.assertNotIn('dummy-pass', json.dumps(a))
        self.assertNotIn('dummy-user', json.dumps(a))
        self.assertNotIn('Example', json.dumps(a))

    def test_wrong_pin(self):
        blob = crypto.seal(PAYLOAD, self.material, self.keys, 1)
        with self.assertRaises(crypto.WrongPIN):
            crypto.unlock_keys(blob, '999999')

    def test_authentication_covers_header_and_ciphertext(self):
        blob = crypto.seal(PAYLOAD, self.material, self.keys, 1)
        for field in ('generation', 'iterations', 'nonce', 'salt', 'verifier', 'ciphertext', 'tag'):
            altered = dict(blob)
            if isinstance(altered[field], int):
                altered[field] += 1
            else:
                altered[field] = ('1' if altered[field][0] != '1' else '2') + altered[field][1:]
            with self.assertRaises(crypto.IntegrityError, msg=field):
                crypto.unseal(altered, self.keys)

    def test_kdf_and_input_bounds(self):
        blob = crypto.seal(PAYLOAD, self.material, self.keys, 1)
        for value in (0, True, 100001, '4000'):
            changed = dict(blob, iterations=value)
            with self.assertRaises(crypto.IntegrityError):
                crypto.check_header(changed)
        for field, value in [('password', 'x\n'), ('site', ' '), ('username', 'x'*513)]:
            entry = dict(DUMMY[0])
            entry[field] = value
            with self.assertRaises(ValueError):
                crypto.check_entries([entry])

    def test_legacy_import(self):
        salt, nonce = b'0'*16, b'1'*16
        keys = crypto.derive_keys('7', salt, 4000)
        plaintext = json.dumps(DUMMY).encode()
        ciphertext = bytearray(len(plaintext))
        HostAES(keys[0], 1, nonce).encrypt_into(plaintext, ciphertext)
        meta = {'version': 1, 'iterations': 4000, 'salt': crypto.hex_encode(salt),
                'verifier': crypto.hex_encode(crypto.hmac_sha256(keys[1], b'pico-vault-pin-check-v1'))}
        blob = {'version': 1, 'nonce': crypto.hex_encode(nonce), 'ciphertext': crypto.hex_encode(ciphertext),
                'tag': crypto.hex_encode(crypto.hmac_sha256(keys[1], b'pico-vault-v1'+nonce+bytes(ciphertext)))}
        self.assertEqual(crypto.legacy_open(meta, blob, '7'), DUMMY)


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.material, cls.keys = crypto.new_material('012345')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.sd = Path(self.temp.name)
        self.store = Store(str(self.sd/'pico-vault'), str(self.sd))

    def tearDown(self):
        self.temp.cleanup()

    def save(self, payload=PAYLOAD):
        self.store.save(payload, self.material, self.keys)

    def test_new_and_legacy_detection_never_initializes_partial_vault(self):
        self.assertEqual(self.store.status(), 'new')
        (self.sd/'vault_data.json').write_text('{}')
        self.assertEqual(self.store.status(), 'incomplete')
        (self.sd/'vault_meta.json').write_text('{}')
        self.assertEqual(self.store.status(), 'legacy')
        (self.sd/'pico-vault').mkdir()
        self.assertEqual(self.store.status(), 'incomplete')

    def test_settings_and_credentials_round_trip_in_one_snapshot(self):
        self.save()
        settings = dict(DEFAULT_SETTINGS, keyboard_layout='DE')
        self.save({'entries': DUMMY, 'settings': settings})
        payload, material, keys = self.store.open('012345')
        self.assertEqual(payload['settings'], settings)
        self.assertEqual(payload['entries'], DUMMY)
        self.assertEqual(self.store.generation, 2)

    def test_torn_write_requires_explicit_recovery(self):
        self.save()
        self.save()
        (self.sd/'pico-vault/vault-b.json').write_text('{broken')
        with self.assertRaises(crypto.IntegrityError):
            self.store.open('012345')
        payload, material, keys = self.store.open('012345', recovery=True)
        self.assertEqual(payload, PAYLOAD)
        self.store.save(payload, material, keys)
        self.assertEqual(self.store.open('012345')[0], PAYLOAD)

    def test_valid_shape_with_invalid_tag_never_silently_rolls_back(self):
        self.save()
        self.save()
        path = self.sd/'pico-vault/vault-b.json'
        blob = read_json(str(path))
        blob['tag'] = '00'*32
        path.write_text(json.dumps(blob))
        with self.assertRaises(crypto.IntegrityError):
            self.store.open('012345')
        self.assertEqual(self.store.open('012345', recovery=True)[0], PAYLOAD)

    def test_failed_save_preserves_previous_and_records_pending(self):
        self.save()
        import vault_app.storage as storage
        real_write = storage.write_checked
        def fail_snapshot(path, value):
            if path.endswith('vault-b.json'):
                Path(path).write_text('{')
                raise OSError('injected full card')
            return real_write(path, value)
        with patch.object(storage, 'write_checked', fail_snapshot):
            with self.assertRaises(OSError):
                self.save()
        self.assertTrue((self.sd/'pico-vault/write.pending').exists())
        with self.assertRaises(crypto.IntegrityError):
            self.store.open('012345')
        self.assertEqual(self.store.open('012345', recovery=True)[0], PAYLOAD)

    def test_pending_alone_is_not_first_time_setup(self):
        (self.sd/'pico-vault').mkdir()
        (self.sd/'pico-vault/write.pending').write_text('')
        self.assertEqual(self.store.status(), 'v2')
        with self.assertRaises(crypto.IntegrityError):
            self.store.open('012345')


class ResetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.sd, self.pico = self.root/'sd', self.root/'pico'
        self.sd.mkdir()
        self.pico.mkdir()
        self.hw = Hardware(self.sd)
        self.reset = Reset(self.hw, str(self.pico), str(self.sd))

    def tearDown(self):
        self.temp.cleanup()

    def test_requires_persistent_intent(self):
        with self.assertRaises(RuntimeError):
            self.reset.execute()
        self.assertEqual(self.hw.formats, 0)

    def test_all_sd_files_removed_but_pico_firmware_survives(self):
        (self.sd/'unrelated.txt').write_text('must be erased in whole-card reset')
        (self.sd/'nested').mkdir()
        (self.sd/'nested/other.txt').write_text('dummy')
        (self.pico/'code.py').write_text('firmware')
        self.reset.begin()
        self.reset.execute()
        self.assertEqual(list(self.sd.iterdir()), [])
        self.assertTrue(self.reset.pending())
        self.reset.finish()
        self.assertFalse(self.reset.pending())
        self.assertEqual((self.pico/'code.py').read_text(), 'firmware')

    def test_failure_or_reboot_keeps_pending_without_auto_format(self):
        self.reset.begin()
        self.hw.fail_format = True
        with self.assertRaises(OSError):
            self.reset.execute()
        rebooted = Reset(self.hw, str(self.pico), str(self.sd))
        self.assertTrue(rebooted.pending())
        self.assertEqual(self.hw.formats, 1)
        self.hw.fail_format = False
        rebooted.execute()
        rebooted.finish()
        self.assertFalse(rebooted.pending())

    def test_even_empty_or_one_remaining_marker_blocks_normal_boot(self):
        Path(self.reset.markers[0]).write_text('')
        self.assertTrue(self.reset.pending())

    def test_marker_write_failure_prevents_format(self):
        with patch('builtins.open', side_effect=OSError('readonly Pico')):
            with self.assertRaises(OSError):
                self.reset.begin()
        self.assertEqual(self.hw.formats, 0)

    def test_application_returns_to_new_pin_setup(self):
        app = App(self.hw)
        app.reset = self.reset
        app.attempts = Attempts(str(self.pico))
        app.maintenance = MaintenanceConfig(str(self.pico/'vault-maintenance.json'))
        app.maintenance.save(True)
        app.browser_config = BrowserConfig(str(self.pico/'vault-browser.json'))
        app.typing_config = TypingConfig(str(self.pico/'vault-typing.json'))
        app.typing_config.save(True)
        app.browser_config.save(True)
        app.pairing = Pairing(str(self.pico/'vault-pairing.json'))
        app.pairing.save('aa'*16, 'bb'*32)
        app.unlocked = True
        app.full_reset()
        self.assertEqual(app.notice_return, 'setup')
        app.route(app.notice_return)
        self.assertEqual(app.state, 'new_pin')
        self.assertEqual(app.screen.value, '')
        self.assertFalse(app.unlocked)
        self.assertFalse(self.reset.pending())
        self.assertFalse(app.maintenance.enabled())
        self.assertFalse(app.browser_config.enabled())
        self.assertTrue(app.typing_config.enabled())
        self.assertIsNone(app.pairing.read())


class InteractionTests(unittest.TestCase):
    def test_reset_requires_unlock_or_prior_persistent_intent(self):
        with tempfile.TemporaryDirectory() as root:
            hw = Hardware()
            app = App(hw)
            app.reset = Reset(hw, root, root)
            with self.assertRaises(RuntimeError):
                app.full_reset()
            self.assertEqual(hw.formats, 0)

    def test_reset_needs_a_fresh_three_second_hold(self):
        hw = Hardware()
        app = App(hw)
        app.unlocked = True
        app.last_activity = 0
        app.route('reset_warning')
        self.assertEqual(app.screen.selected, 0)
        app.action('reset_hold')
        called = []
        app.full_reset = lambda: called.append(True)
        app.input.pressed = app.input.raw = True
        app.input.down_at = 1
        app.tick(3.9, 0, 'hold')
        self.assertEqual(called, [])
        app.tick(4.01, 0, None)
        self.assertEqual(called, [True])

    def test_hardware_format_targets_only_spi_card_after_unmount(self):
        events = []
        class Card:
            def writeblocks(self, block, data):
                events.append(('write', block))
                self.data = data
            def readblocks(self, block, data):
                events.append(('read', block))
                data[:] = self.data
        class VFS:
            def __init__(self, card):
                events.append(('vfs', card))
            @staticmethod
            def mkfs(card):
                events.append(('mkfs', card))
        storage = types.SimpleNamespace(VfsFat=VFS,
                    umount=lambda path: events.append(('umount', path)),
                    mount=lambda vfs, path: events.append(('mount', path)))
        modules = {name: types.ModuleType(name) for name in ('board', 'busio', 'digitalio', 'rotaryio', 'supervisor')}
        modules['storage'] = storage
        with patch.dict(sys.modules, modules):
            from vault_app.board_config import Hardware as RealHardware
            hw = RealHardware.__new__(RealHardware)
            hw.sd = Card()
            hw.mounted = True
            hw.format_sd()
        self.assertEqual(events[0], ('umount', '/sd'))
        self.assertEqual(events[1:3], [('write', 0), ('read', 0)])
        self.assertEqual(events[3], ('mkfs', hw.sd))
        self.assertEqual(events[-1], ('mount', '/sd'))
        self.assertTrue(hw.mounted)

    def test_hold_has_no_release_click_and_bounce_is_ignored(self):
        encoder = types.SimpleNamespace(position=0)
        button = types.SimpleNamespace(value=True)
        source = Input(encoder, button, 0)
        button.value = False
        self.assertEqual(source.poll(.1)[1], None)
        button.value = True
        source.poll(.12)
        button.value = False
        source.poll(.2)
        source.poll(.26)
        self.assertEqual(source.poll(1.1)[1], 'hold')
        button.value = True
        source.poll(1.2)
        self.assertIsNone(source.poll(1.26)[1])

    def test_held_at_boot_cannot_authorize_reset(self):
        source = Input(types.SimpleNamespace(position=0), types.SimpleNamespace(value=False), 0)
        self.assertEqual(source.poll(4), (0, None))
        self.assertEqual(source.held_seconds(4), 0)

    def test_editor_mask_delete_and_cancel(self):
        editor = Editor('PIN', value='123456', minimum=6, secret=True, pin=True)
        self.assertNotIn('123456', '\n'.join(editor.lines()))
        editor.choice = 10  # Delete
        editor.handle(0, 'click')
        self.assertEqual(editor.value, '12345')
        editor.choice = 11
        self.assertIsNone(editor.handle(0, 'click'))
        self.assertEqual(editor.handle(0, 'hold'), 'cancel')
        self.assertEqual(editor.value, '')

    def test_auto_enter_for_every_mode(self):
        for mode in ('username', 'password', 'both'):
            plan = plan_output('user', 'pass', mode, 'US')
            self.assertEqual(plan[-1], (40,))
            self.assertEqual(plan.count((40,)), 1)
            self.assertEqual(plan.count((43,)), 1 if mode == 'both' else 0)
        self.assertEqual(plan_output('a', 'b', 'both', 'US'), [(4,), (43,), (5,), (40,)])

    def test_layout_preflight_and_de_specific_keys(self):
        self.assertEqual(character_plan('y', 'DE'), [(29,)])
        self.assertEqual(character_plan('z', 'DE'), [(28,)])
        self.assertEqual(character_plan('@', 'DE'), [(230, 20)])
        self.assertEqual(character_plan('^', 'DE'), [(53,), (44,)])
        self.assertEqual(character_plan('?', 'US'), [(225, 56)])
        for value in ('dummy\n', 'dummy💥'):
            with self.assertRaises(ValueError):
                plan_output('user', value, 'both', 'US')

    def test_sender_releases_keys_after_transport_failure(self):
        keyboard = Keyboard()
        sender = Sender(keyboard)
        sender.start([(4,), (40,)], 0)
        keyboard.send = lambda *args: (_ for _ in ()).throw(OSError('transport'))
        with self.assertRaises(OSError):
            sender.tick(1)
        self.assertGreaterEqual(keyboard.releases, 2)
        sender.cancel()
        self.assertFalse(sender.busy)

    def test_selection_does_not_type_before_separate_confirmation(self):
        hw = Hardware()
        app = App(hw)
        app.typing_config = types.SimpleNamespace(enabled=lambda: False)
        app.entries = DUMMY
        app.entry_index = 0
        app.unlocked = True
        app.route('detail')
        app.action('type:both')
        self.assertEqual(hw.keyboard.reports, [])
        self.assertEqual(app.screen.selected, 0)  # Cancel default.
        app.action('send')
        self.assertEqual(hw.keyboard.reports, [])  # Sender runs on next tick.
        now = 1e20
        while app.sender.busy:
            app.sender.tick(now)
        self.assertEqual(hw.keyboard.reports[-1], (40,))
        self.assertIn((43,), hw.keyboard.reports)

    def test_timeout_cancels_editor_and_approval_before_click(self):
        for screen in ('edit', 'type'):
            hw = Hardware()
            app = App(hw)
            app.unlocked = True
            app.entries = DUMMY
            app.entry_index = 0
            app.last_activity = 0
            if screen == 'edit':
                app.start_edit(True)
            else:
                app.action('type:password')
            app.tick(121, 0, 'click')
            self.assertFalse(app.unlocked)
            self.assertIsNone(app.draft)
            self.assertEqual(app.entries, [])
            self.assertEqual(hw.keyboard.reports, [])

    def test_usb_disconnect_locks_session(self):
        hw = Hardware()
        app = App(hw)
        app.unlocked = True
        app.entries = DUMMY
        hw.connected = False
        app.tick(0, 0, None)
        self.assertFalse(app.unlocked)
        self.assertEqual(app.state, 'locked')

    def test_import_plaintext_is_discarded_on_timeout(self):
        app = App(Hardware())
        app.import_entries = DUMMY
        app.last_activity = 0
        routed = []
        app.route = lambda state: routed.append(state)
        app.tick(121, 0, None)
        self.assertIsNone(app.import_entries)
        self.assertEqual(routed, ['boot'])

    def test_failed_attempts_persist_and_corruption_does_not_clear(self):
        with tempfile.TemporaryDirectory() as root:
            attempts = Attempts(root)
            self.assertEqual(attempts.failed(), 2)
            self.assertEqual(Attempts(root).delay(), 2)
            Path(attempts.paths[0]).write_text('{')
            self.assertEqual(attempts.delay(), 60)
            attempts.clear()
            self.assertEqual(attempts.delay(), 0)


if __name__ == '__main__':
    unittest.main()
