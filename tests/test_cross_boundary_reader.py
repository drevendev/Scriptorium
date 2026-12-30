"""Exact retained source-free replay and three-work public projection."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAIR = ROOT / "assets/bely-tolstoy-boundaries-diagnostic.json"
ANNA = ROOT / "benchmarks/fantlab/work270306-word-boundaries.json"
PAGE = ROOT / "word-density.html"
DIGEST = "157d6db6cd341370ecf5fe1d278ae95e92158dccb494d21a8c517ff849a1cd5a"

def signed(n):
    return ("+" if n > 0 else "−" if n < 0 else "") + f"{abs(n):,}".replace(",", " ")

class CrossBoundaryReaderTests(unittest.TestCase):
    def assert_projection(self, html, raw):
        self.assertEqual(sha256(raw).hexdigest(), DIGEST)
        pair = json.loads(raw)
        anna = json.loads(ANNA.read_bytes())
        self.assertEqual(pair["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(pair["fantlab_analyzer_input_match"], "UNKNOWN")
        self.assertFalse(pair["source_text_included"])
        self.assertFalse(pair["m2_parity_admissible"])
        ids = [row["id"] for row in anna["probe"]["variants"]]
        self.assertEqual(len(set(ids)), 7)
        expected = {}
        rates = {}
        inputs = [("anna", anna["probe"], 253275)]
        for key in ("left", "right"):
            work = pair["works"][key]
            self.assertEqual(work["probe"]["normalized_sha256"],
                             pair["source_evidence"][key]["normalized_sha256"])
            inputs.append((key, work["probe"], work["fantlab_reference"]["word_count"]))
        for key, probe, reference in inputs:
            self.assertEqual(probe["normalization_profile"], "scriptorium-text-v1")
            self.assertEqual(probe["source_identity_to_fantlab"], "UNKNOWN")
            self.assertFalse(probe["source_text_embedded"])
            self.assertEqual([row["id"] for row in probe["variants"]], ids)
            base = probe["variants"][0]["word_count"]
            for row in probe["variants"]:
                n = row["word_count"] - reference
                self.assertEqual(row["delta_from_current_words"], row["word_count"] - base)
                self.assertAlmostEqual(row["delta_per_1000_current_words"],
                                       (row["word_count"] - base)*1000/base, places=6)
                if key != "anna":
                    self.assertEqual(n, pair["works"][key]["signed_word_gaps"][row["id"]])
                expected[f'{key}:{row["id"]}'] = (str(n), signed(n))
                if row["id"] == "split_ascii_hyphen":
                    rates[key] = Decimal(str(row["delta_per_1000_current_words"]))
        section = html.split('<section class="gap-panel" id="cross-boundaries"', 1)[1].split("</section>", 1)[0]
        cells = re.findall(r'<data data-cross-gap="([^"]+)" value="([^"]+)">([^<]+)</data>', section)
        self.assertEqual(len(cells), 21)
        self.assertEqual({key: (value, visible) for key, value, visible in cells}, expected)
        bars = re.findall(r'<data data-cross-rate="([^"]+)" value="([^"]+)">([^<]+)</data>.*?width:([0-9.]+)%', section, re.S)
        self.assertEqual(len(bars), 3)
        for key, raw_rate, visible, width in bars:
            self.assertEqual(Decimal(raw_rate), rates[key])
            self.assertEqual(visible, f"{rates[key]:.2f}".replace(".", ","))
            self.assertEqual(width, f"{rates[key]*5:.4f}")
        for marker in ('DIAGNOSTIC_ONLY', 'UNKNOWN', 'M2: 0/5', 'tabindex="0"',
                       'scope="row"', 'нельзя складывать', DIGEST,
                       'href="./assets/bely-tolstoy-boundaries-diagnostic.json" download'):
            self.assertIn(marker, section)
        self.assertNotIn("<script", section)
        self.assertIn('href="#cross-boundaries"', html)

    def test_exact_projection(self):
        self.assert_projection(PAGE.read_text(encoding="utf-8"), PAIR.read_bytes())

    def test_detect_visible_drift_and_receipt_drift(self):
        html, raw = PAGE.read_text(encoding="utf-8"), PAIR.read_bytes()
        for altered in (
            html.replace('data-cross-gap="left:split_ascii_hyphen" value="6393">+6 393',
                         'data-cross-gap="left:split_ascii_hyphen" value="6393">+6 392'),
            html.replace('data-cross-rate="left" value="17.294528">17,29',
                         'data-cross-rate="left" value="17.294528">17,28'),
        ):
            self.assertNotEqual(altered, html)
            with self.assertRaises(AssertionError):
                self.assert_projection(altered, raw)
        with self.assertRaises(AssertionError):
            self.assert_projection(html, raw + b"\n")
