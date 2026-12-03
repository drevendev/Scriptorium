"""Exact source-free #704 projection and the four-work Reader chart contract."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets/bely-tolstoy-richness-diagnostic.json"
EXPECTED_SHA = "1d571923fb4bf52b649169168906f64611efd9e3a1687e28e1dead5c55b0fb24"

def validate_bytes(raw):
    if hashlib.sha256(raw).hexdigest() != EXPECTED_SHA:
        raise ValueError("unreviewed cross-author richness projection")
    return json.loads(raw, parse_float=Decimal)

class FourWorkRichnessTests(unittest.TestCase):
    def test_receipt_identity_and_boundary(self):
        data = validate_bytes(ASSET.read_bytes())
        baseline = json.loads((ROOT / "assets/bely-tolstoy-lexical-diagnostic.json").read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        self.assertEqual(data["compatibility_status"], "extension")
        for key in ("m2_parity_admissible", "source_text_included", "per_form_data_included"):
            self.assertIs(data[key], False)
        for actual, expected in zip(data["works"], baseline["works"], strict=True):
            for key in ("id", "title", "edition_id", "revision_id", "normalized_sha256", "characters_including_spaces", "word_tokens", "distinct_forms"):
                self.assertEqual(actual[key], expected[key])
            self.assertEqual(actual["raw_sha256"], actual["normalized_sha256"])
        self.assertEqual([row["sample_word_tokens"] for row in data["rows"]], [100, 1000, 10000])
        for row in data["rows"]:
            self.assertEqual(row["status"], "COMPARABLE")
            self.assertEqual(row["right_expected_distinct_forms"] - row["left_expected_distinct_forms"], row["right_minus_left_expected_forms"])
            self.assertTrue(1 <= row["left_expected_distinct_forms"] <= row["right_expected_distinct_forms"] <= row["sample_word_tokens"])

    def test_changed_bytes_refused(self):
        raw = ASSET.read_bytes()
        for old, new in [(b"87.322615", b"88.322615"), (b"NOT_VERIFIED", b"ADMITTED"), (b'"per_form_data_included": false', b'"per_form_data_included": true')]:
            self.assertIn(old, raw)
            with self.assertRaises(ValueError):
                validate_bytes(raw.replace(old, new))

    def test_all_twelve_values_and_scales(self):
        cross = validate_bytes(ASSET.read_bytes())
        grin = json.loads((ROOT / "assets/grin-richness-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        self.assertEqual(grin["methodology"], cross["methodology"])
        html = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8")
        section = html.split('id="four-work-richness"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="#four-work-richness"', html)
        self.assertEqual(section.count('aria-hidden="true"'), 12)
        for receipt, asset in [(grin, "grin-richness-diagnostic.json"), (cross, "bely-tolstoy-richness-diagnostic.json")]:
            self.assertIn(f'href="./assets/{asset}" download', section)
            for row in receipt["rows"]:
                sample = row["sample_word_tokens"]
                fig = section.split(f'data-richness-sample="{sample}"', 1)[1].split("</figure>", 1)[0]
                for work, side in zip(receipt["works"], ("left", "right"), strict=True):
                    value = row[f"{side}_expected_distinct_forms"]
                    label, width = re.search(
                        f'data-richness-work="{work["id"]}">([^<]+)</strong></p><div class="lex-meter" aria-hidden="true"><span style="width:([0-9.]+)%',
                        fig,
                    ).groups()
                    self.assertEqual(Decimal(label.replace(" ", "").replace(",", ".")), value)
                    self.assertEqual(Decimal(width), Decimal(f"{100*value/sample:.6f}"))
        self.assertNotIn("<script", section)
        self.assertIn("M2: 0/5", section)
