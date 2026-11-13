import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('source_counts', Path(__file__).resolve().parents[1] / 'source_counts.py')
counts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(counts)


class SourceCountTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.current = {'firmware': '2.9', 'companion': '0.9'}

    def files(self, mapping):
        for name, text in mapping.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return list(mapping)

    def test_each_component_counted_once_including_blank_and_final_lines(self):
        paths = self.files({'Pico/v2.9/firmware/code.py': 'one\n\nthree', 'PC/v0.9/vault_companion/ui.py': 'a\nb\n', 'PC/v0.9/firefox/focus.js': 'js\n', 'PC/v0.9/firefox/native_host.py': 'helper\n', 'Pico/v2.9/update.sh': 'shell\n', 'PC/v0.9/vault_companion/firmware-update.sh': 'shell\n', 'Pico/v2.9/tests/test_vault.py': 'test\n', 'tools/source_counts.py': 'tool\n', 'tools/tests/test_counts.py': 'test\n', '.github/workflows/counts.yml': 'workflow\n'})
        result = counts.collect(self.root, self.current, paths + paths)
        self.assertEqual(result['Pico firmware'], {'files': 1, 'lines': 3})
        self.assertEqual(result['Desktop companion'], {'files': 1, 'lines': 2})
        self.assertEqual(result['Firefox extension']['lines'], 1)
        self.assertEqual(result['Firefox native helper']['lines'], 1)
        self.assertEqual(result['Setup and update scripts']['files'], 2)
        self.assertEqual(result['Tests']['files'], 2)
        self.assertEqual(result['Release tooling and CI']['files'], 2)
        self.assertEqual(sum(r['lines'] for r in result.values()), 13)

    def test_vendor_archived_environment_and_nonsource_files_excluded(self):
        paths = self.files({'Pico/v2.8/firmware/code.py': 'old\n', 'PC/v0.8/vault_companion/ui.py': 'old\n', 'Pico/v2.9/firmware/lib/vendor.py': 'third party\n', 'Pico/v2.9/firmware/lib/vendor.mpy': 'binary', 'PC/v0.9/.venv/lib/example.py': 'environment\n', 'README.md': 'docs', '.github/releases.json': '{}', 'PC/v0.9/__pycache__/cache.py': 'cache'})
        result = counts.collect(self.root, self.current, paths)
        self.assertEqual(sum(r['lines'] for r in result.values()), 0)

    def test_added_version_selected_from_registry_record(self):
        paths = self.files({'Pico/v2.10/firmware/code.py': 'new\n', 'PC/v0.10/vault_companion/ui.py': 'new\n', 'Pico/v2.9/firmware/code.py': 'old\n'})
        result = counts.collect(self.root, {'firmware': '2.10', 'companion': '0.10'}, paths)
        self.assertEqual(sum(r['lines'] for r in result.values()), 2)

    def test_section_insert_and_update_preserve_surrounding_readme(self):
        original = '# Project\n\nIntro\n\n## Data and security scope\n\nKeep this.\n'
        section = '## Lines of code\n\nNew counts.\n'
        updated = counts.replace_section(original, section)
        self.assertTrue(updated.startswith('# Project\n\nIntro\n\n'))
        self.assertTrue(updated.endswith('## Data and security scope\n\nKeep this.\n'))
        self.assertEqual(counts.replace_section(updated, section), updated)
        other = counts.replace_section(updated, section.replace('New counts', 'Other counts'))
        self.assertNotIn('New counts', other)
        self.assertIn('Other counts', other)

    def test_section_append_is_idempotent_and_duplicates_are_rejected(self):
        section = '## Lines of code\n\nCounts.\n'
        updated = counts.replace_section('# Project\n', section)
        self.assertEqual(counts.replace_section(updated, section), updated)
        with self.assertRaises(ValueError):
            counts.replace_section(section + '\n' + section, section)

    def test_missing_files_and_symlinks_cannot_count_external_content(self):
        path = self.root / 'link.py'
        path.symlink_to('/outside.py')
        result = counts.collect(self.root, self.current, ['missing.py', 'link.py'])
        self.assertEqual(sum(r['files'] for r in result.values()), 0)


if __name__ == '__main__':
    unittest.main()
