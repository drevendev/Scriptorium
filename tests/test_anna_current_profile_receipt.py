"""Retained current Anna evidence must not silently relabel historical metrics."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "benchmarks/fantlab"
HISTORICAL = FOLDER / "work270306-wikisource-diagnostic.json"
CURRENT = FOLDER / "work270306-current-profile-diagnostic.json"
DASH = "fantlab.punctuation.dash.per_1000_words"


class AnnaCurrentProfileReceiptTests(unittest.TestCase):
    def test_exact_source_and_profile_separation(self):
        raw = HISTORICAL.read_bytes()
        historical = json.loads(raw)
        current = json.loads(CURRENT.read_bytes())
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.assertEqual(blob, "0d5e420abb45e2b9e178df75a479ab7cdd5a4150")
        self.assertEqual(current["evidence"]["historical_receipt_git_blob"], blob)
        for key in ("raw_sha256", "normalized_sha256"):
            self.assertEqual(current["source_text"][key], historical["evidence"][key])
        self.assertEqual(current["source_text"]["edition_match"], "unknown")
        self.assertFalse(current["diagnostic_boundary"]["m2_parity_admissible"])
        self.assertEqual(current["profiles"]["metrics"], "scriptorium-metrics-v4")
        self.assertEqual(current["profiles"]["punctuation"], "scriptorium-punctuation-v2")

    def test_all_reference_fields_and_only_counted_dash_changed(self):
        historical = json.loads(HISTORICAL.read_bytes())["metrics"]
        receipt = json.loads(CURRENT.read_bytes())
        current = receipt["metrics"]
        self.assertEqual(set(current), set(historical))
        self.assertEqual(len(current), 28)
        self.assertEqual(sum(row["actual"] is not None for row in current.values()), 23)
        self.assertEqual([key for key in current if current[key] != historical[key]], [DASH])
        self.assertEqual(current[DASH]["result"], "unresolved")
        counts = receipt["dash_counts"]
        self.assertEqual(counts["historical_v1"] - counts["current_v2"],
                         counts["excluded_lexical_ascii_hyphens"])
        self.assertEqual(counts, {"historical_v1": 12545, "current_v2": 10934,
                                 "excluded_lexical_ascii_hyphens": 1611, "words": 269358})
        self.assertEqual(current[DASH]["actual"], 10934 * 1000 / 269358)
        self.assertEqual(historical[DASH]["actual"], 12545 * 1000 / 269358)
        for key, row in current.items():
            with self.subTest(metric=key):
                self.assertEqual(row["expected"], historical[key]["expected"])
                self.assertEqual(row["result"], historical[key]["result"])
                if row["actual"] is None:
                    self.assertIsNone(row["raw_delta"])
                else:
                    self.assertAlmostEqual(row["raw_delta"], row["actual"] - row["expected"], places=8)
        self.assertEqual(receipt["coverage"]["additional_sentence_count"],
                         "NOT_EXPORTED_BY_THIS_REFERENCE_REPLAY")
