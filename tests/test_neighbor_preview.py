"""The public no-JS neighbor summary must be an exact pinned CLI projection."""
from pathlib import Path
import unittest

from scriptorium.neighbor_preview import END, START, render_preview

ROOT = Path(__file__).resolve().parents[1]


class PreviewTests(unittest.TestCase):
    def test_exact_static_projection(self):
        raw = (ROOT / 'assets/evidence-snapshot.json').read_bytes()
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertEqual(html.count(START), 1)
        self.assertEqual(html.count(END), 1)
        fragment = html[html.index(START):html.index(END) + len(END)] + '\n'
        self.assertEqual(fragment, render_preview(raw))
        self.assertEqual(fragment.count('data-neighbor-anchor='), 11)
        self.assertEqual(fragment.count('<li>'), 30)
        self.assertEqual(fragment.count('Первое место: да;'), 2)
        self.assertEqual(fragment.count('состав тройки: да.'), 1)
        self.assertIn('Нет совместимых редакций', fragment)
        self.assertNotIn('<script', fragment)
        self.assertIn('M2: 0/5', fragment)
        self.assertIn('неверная маркировка профиля', html)

    def test_reject_modified_snapshot(self):
        raw = (ROOT / 'assets/evidence-snapshot.json').read_bytes()
        with self.assertRaises(ValueError):
            render_preview(raw + b'\n')


if __name__ == '__main__':
    unittest.main()
