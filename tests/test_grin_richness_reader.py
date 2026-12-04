"""Frozen numerical public projection, independent of the private contrast schema."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets/grin-richness-diagnostic.json"
EXPECTED_SHA = "969c47003f28687b91ff2d399cb2aa13ad8aac088b2015e7c2a450f4e845a10d"

def validate_bytes(raw):
    # This is a fixed, reviewed projection, not a generic report parser.
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA:
        raise ValueError("unreviewed richness projection")
    return json.loads(raw, parse_float=Decimal)

class GrinRichnessReaderTests(unittest.TestCase):
    def test_receipt_identity_and_counts(self):
        data = validate_bytes(ASSET.read_bytes())
        baseline = json.loads((ROOT / "assets/grin-lexical-diagnostic.json").read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        for key in ("m2_parity_admissible", "source_text_included", "per_form_data_included"):
            self.assertIs(data[key], False)
        for actual, expected in zip(data["works"], baseline["works"], strict=True):
            for key in ("id", "title", "edition_id", "normalized_sha256", "characters_including_spaces", "word_tokens", "distinct_forms"):
                self.assertEqual(actual[key], expected[key])
        self.assertEqual([row["sample_word_tokens"] for row in data["rows"]], [100, 1000, 10000])
        for row in data["rows"]:
            self.assertEqual(row["status"], "COMPARABLE")
            self.assertEqual(row["right_expected_distinct_forms"] - row["left_expected_distinct_forms"], row["right_minus_left_expected_forms"])
            self.assertTrue(1 <= row["right_expected_distinct_forms"] <= row["left_expected_distinct_forms"] <= row["sample_word_tokens"])

    def test_frozen_bytes_reject_numeric_or_scope_drift(self):
        raw = ASSET.read_bytes()
        for old, new in [(b"88.915546", b"89.915546"), (b"NOT_VERIFIED", b"ADMITTED"), (b'"source_text_included": false', b'"source_text_included": true')]:
            self.assertIn(old, raw)
            with self.assertRaises(ValueError):
                validate_bytes(raw.replace(old,new))

    def test_visible_numbers_and_scales_match_receipt(self):
        data = validate_bytes(ASSET.read_bytes())
        html = (ROOT / "lexical-grin.html").read_text(encoding="utf-8")
        section = html.split('id="equal-token-richness"',1)[1].split("</section>",1)[0]
        self.assertIn('href="#equal-token-richness"', html)
        self.assertIn('href="./assets/grin-richness-diagnostic.json" download', section)
        self.assertNotIn("<script", section)
        self.assertEqual(section.count('aria-hidden="true"'), 6)
        for row in data["rows"]:
            sample = row["sample_word_tokens"]
            fig = section.split(f'data-sample="{sample}"',1)[1].split("</figure>",1)[0]
            for side in ("left","right"):
                value = row[side+"_expected_distinct_forms"]
                label = re.search(f'data-side="{side}">([^<]+)', fig).group(1)
                self.assertEqual(Decimal(label.replace(" ","").replace(",",".")), value)
                self.assertIn(f"width:{100*value/sample:.6f}%", fig)
            delta = f'{row["right_minus_left_expected_forms"]:.6f}'.replace(".",",")
            self.assertIn(delta, fig)
        self.assertIn("M2 0/5", section)
