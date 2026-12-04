from collections import Counter
import io
from pathlib import Path
import sys
import tokenize
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "firmware"))
from vault_app import generator
from vault_app.app import App
from vault_app.hid import plan_output
from vault_app.screens import Editor


class Hardware:
    def __init__(self):
        self.encoder = types.SimpleNamespace(position=0)
        self.button = types.SimpleNamespace(value=True)

    def usb_connected(self):
        return True


class GeneratorTests(unittest.TestCase):
    def groups(self, layout):
        return generator.supported_groups(Editor.GROUPS, layout)

    def editor(self, secret=False, layout='US', value='previous'):
        editor = Editor('Password' if secret else 'Username', value=value, secret=secret,
                        allow_random=True, layout=layout)
        editor.choice = editor.options().index('Random')
        editor.handle(0, 'click')
        return editor

    def test_supported_groups_match_keyboard_layout(self):
        us, de = self.groups('US'), self.groups('DE')
        self.assertEqual(len(us), 4)
        self.assertEqual(len(de), 5)
        self.assertTrue(all(character not in ''.join(us) for character in 'äöüÄÖÜß€§°'))
        self.assertTrue(all(character in ''.join(de) for character in 'äöüÄÖÜß€§°'))

    def test_exact_length_and_every_group_including_minimum_and_maximum(self):
        for layout in ('US', 'DE'):
            groups = self.groups(layout)
            for length in (len(groups), 10, 512):
                value = generator.generate(length, groups)
                self.assertEqual(len(value), length)
                self.assertTrue(all(any(character in group for character in value) for group in groups))
                self.assertTrue(all(character in ''.join(groups) for character in value))
                self.assertEqual(plan_output(value, value, 'both', layout)[-1], (40,))

    def test_invalid_lengths_and_layout_rejected(self):
        for value in (0, -1, 3, 513, True, 10.5, '10'):
            with self.assertRaises(ValueError):
                generator.generate(value, self.groups('US'))
        with self.assertRaises(ValueError):
            self.groups('unknown')

    def test_missing_groups_rejected(self):
        for groups in ((), ('',), (1,)):
            with self.assertRaises(ValueError):
                generator.generate(10, groups)

    def test_rejection_sampling_does_not_bias_character_indices(self):
        state = [0]
        def stream(length):
            output = bytes((state[0] + index) % 256 for index in range(length))
            state[0] += length
            return output
        with patch.object(generator, 'random_bytes', side_effect=stream):
            source = generator.RandomSource()
            counts = Counter(source.below(97) for _ in range(194))
            self.assertEqual(counts, Counter({index: 2 for index in range(97)}))
            self.assertEqual(source.below(97), 0)

    def test_unavailable_or_stuck_entropy_fails_without_fallback(self):
        with patch.object(generator, 'random_bytes', side_effect=OSError('no entropy')):
            with self.assertRaises(OSError):
                generator.generate(10, self.groups('US'))
        with patch.object(generator, 'random_bytes', return_value=b'\xff' * 32):
            with self.assertRaises(RuntimeError):
                generator.RandomSource().below(97)
        with patch.object(generator, 'random_bytes', return_value=b'\x00' * 32):
            with self.assertRaises(RuntimeError):
                generator.generate(4, self.groups('US'))

    def test_generation_retries_values_missing_a_group(self):
        with patch.object(generator.RandomSource, 'below', side_effect=[0, 0, 0, 1]) as choose:
            self.assertEqual(generator.generate(2, ('a', 'B')), 'aB')
        self.assertEqual(choose.call_count, 4)

    def test_length_prompt_defaults_to_ten_and_clamps_encoder_movement(self):
        for layout, minimum in (('US', 4), ('DE', 5)):
            editor = self.editor(layout=layout)
            self.assertEqual(editor.random_length, 10)
            editor.handle(7, None)
            self.assertEqual(editor.random_length, 17)
            editor.handle(-1000, None)
            self.assertEqual(editor.random_length, minimum)
            editor.handle(1000, None)
            self.assertEqual(editor.random_length, 512)
            self.assertTrue(all(len(line) <= 20 for line in editor.lines()))

    def test_random_is_available_for_username_and_password_only(self):
        app = App(Hardware())
        app.unlocked = True
        app.draft = {'site': '', 'username': '', 'password': ''}
        for index, expected in ((0, False), (1, True), (2, True)):
            app.field_index = index
            app.edit_field()
            self.assertEqual('Random' in app.screen.options(), expected)
        self.assertNotIn('Random', Editor('PIN', pin=True, allow_random=True).options())

    def test_generate_fills_field_without_finishing_editor_or_saving(self):
        editor = self.editor(value='previous')
        with patch('vault_app.screens.generate', return_value='aB3!xY7?cD') as generate:
            result = editor.handle(0, 'click')
        self.assertIsNone(result)
        self.assertIsNone(editor.random_length)
        self.assertEqual(editor.value, 'aB3!xY7?cD')
        self.assertEqual(editor.notice, 'Generated 10 chars')
        generate.assert_called_once_with(10, self.groups('US'))
        editor.choice = editor.options().index('Done')
        self.assertEqual(editor.handle(0, 'click'), 'done')

    def test_password_stays_masked_after_generation(self):
        editor = self.editor(secret=True)
        with patch('vault_app.screens.generate', return_value='aB3!xY7?cD'):
            editor.handle(0, 'click')
        shown = '\n'.join(editor.lines())
        self.assertNotIn('aB3!xY7?cD', shown)
        self.assertIn('**********', shown)

    def test_cancel_length_preserves_previous_value_and_does_not_generate(self):
        editor = self.editor(value='previous')
        with patch('vault_app.screens.generate', side_effect=AssertionError('must not generate')):
            self.assertIsNone(editor.handle(0, 'hold'))
        self.assertEqual(editor.value, 'previous')
        self.assertIsNone(editor.random_length)
        self.assertIsNone(editor.random_groups)
        self.assertIn('Random', editor.options())

    def test_generation_failure_preserves_previous_value_and_hides_exception(self):
        editor = self.editor(secret=True, value='previous')
        with patch('vault_app.screens.generate', side_effect=OSError('secret error content')):
            editor.handle(0, 'click')
        self.assertEqual(editor.value, 'previous')
        self.assertIsNone(editor.random_length)
        self.assertEqual(editor.notice, 'Random failed: retry')
        self.assertNotIn('secret error content', '\n'.join(editor.lines()))

    def test_regenerate_replaces_value_and_delete_still_works(self):
        editor = self.editor()
        with patch('vault_app.screens.generate', return_value='firstValue'):
            editor.handle(0, 'click')
        editor.choice = editor.options().index('Random')
        editor.handle(0, 'click')
        with patch('vault_app.screens.generate', return_value='otherValue'):
            editor.handle(0, 'click')
        self.assertEqual(editor.value, 'otherValue')
        editor.choice = editor.options().index('Delete')
        editor.handle(0, 'click')
        self.assertEqual(editor.value, 'otherValu')

    def test_generation_uses_configured_layout_while_editing_existing_entry(self):
        app = App(Hardware())
        app.unlocked = True
        app.entries = [{'site': 'Dummy', 'username': 'old-user', 'password': 'old-password'}]
        app.entry_index = 0
        app.settings['keyboard_layout'] = 'DE'
        app.start_edit(True)
        app.field_index = 1
        app.edit_field()
        app.screen.choice = app.screen.options().index('Random')
        app.screen.handle(0, 'click')
        self.assertEqual(len(app.screen.random_groups), 5)
        with patch('vault_app.screens.generate', return_value='aB3!äxY7?c'):
            app.screen.handle(0, 'click')
        app.editor_done()
        self.assertEqual(app.draft['username'], 'aB3!äxY7?c')
        self.assertEqual(app.entries[0]['username'], 'old-user')
        self.assertEqual(app.field_index, 2)

    def test_autolock_cancels_length_prompt_before_generation(self):
        app = App(Hardware())
        app.unlocked = True
        app.last_activity = 0
        app.draft = {'site': 'Dummy', 'username': 'old-user', 'password': 'old-password'}
        app.field_index = 2
        app.edit_field()
        app.screen.choice = app.screen.options().index('Random')
        app.screen.handle(0, 'click')
        with patch('vault_app.screens.generate', side_effect=AssertionError('must not generate')):
            app.tick(121, 0, 'click')
        self.assertFalse(app.unlocked)
        self.assertIsNone(app.draft)
        self.assertEqual(app.state, 'locked')

    def test_changed_and_new_code_has_no_comments(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('app.py', 'screens.py', 'settings.py', 'generator.py'):
            path = root/'firmware/vault_app'/name
            tokens = tokenize.generate_tokens(io.StringIO(path.read_text()).readline)
            self.assertFalse(any(token.type == tokenize.COMMENT for token in tokens), name)


if __name__ == '__main__':
    unittest.main()
