"""Exact source-free receipt for the additive browser pair projection."""
from pathlib import Path
import unittest

from scriptorium.reader_current_snapshot import RECEIPT_BLOB, RECEIPT_PATH
from scriptorium.reader_snapshot import git_blob

ROOT = Path(__file__).resolve().parents[1]


class CurrentWebPairReceiptTests(unittest.TestCase):
    def test_exact_public_receipt(self):
        receipt = (ROOT / "assets/anna-current-profile-diagnostic.json").read_bytes()
        self.assertEqual(receipt, (ROOT / RECEIPT_PATH).read_bytes())
        self.assertEqual(git_blob(receipt), RECEIPT_BLOB)
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count('id="profile-pair-v3"'), 1)
        self.assertEqual(html.count('id="profile-pair-v2"'), 1)
        self.assertIn('href="./assets/anna-current-profile-diagnostic.json"', html)
