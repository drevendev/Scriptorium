"""The public no-JS neighbor summary must be an exact pinned CLI projection."""
from pathlib import Path
import unittest

from scriptorium.neighbor_preview import CURRENT_END, CURRENT_START, END, START, render_preview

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

    def test_exact_current_projection(self):
        raw = (ROOT / 'assets/evidence-snapshot.json').read_bytes()
        receipt = (ROOT / 'benchmarks/fantlab/work270306-current-profile-diagnostic.json').read_bytes()
        html = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertEqual(html.count(CURRENT_START), 1)
        self.assertEqual(html.count(CURRENT_END), 1)
        fragment = html[html.index(CURRENT_START):html.index(CURRENT_END) + len(CURRENT_END)] + '\n'
        self.assertEqual(fragment, render_preview(raw, anna_receipt=receipt))
        self.assertEqual(fragment.count('data-current-neighbor-anchor='), 11)
        self.assertEqual(fragment.count('<li>'), 33)
        self.assertEqual(fragment.count('#profile-pair-v3'), 33)
        self.assertIn('href="?current_left=anna&amp;current_right=waves#profile-pair-v3"', fragment)
        self.assertIn('href="?current_left=waves&amp;current_right=anna#profile-pair-v3"', fragment)
        self.assertNotIn('current_left=anna&amp;current_right=anna', fragment)
        self.assertEqual(fragment.count('Первое место: да;'), 3)
        self.assertEqual(fragment.count('состав тройки: да.'), 1)
        self.assertNotIn('Нет совместимых редакций', fragment)
        self.assertNotIn('<script', fragment)
        self.assertIn('7b3409ed4a4f025031aadc7820b2b723e808b7e3', fragment)
        self.assertIn('7a6c6fd90f90be42465638017ab4872a54029463', fragment)
        self.assertIn('M2: 0/5', fragment)
        with self.assertRaises(ValueError):
            render_preview(raw, anna_receipt=receipt + b' ')
        with self.assertRaises(ValueError):
            render_preview(raw + b' ', anna_receipt=receipt)

    def test_reject_modified_snapshot(self):
        raw = (ROOT / 'assets/evidence-snapshot.json').read_bytes()
        with self.assertRaises(ValueError):
            render_preview(raw + b'\n')


if __name__ == '__main__':
    unittest.main()
