"""Exact source-free #706 Reader projection."""
from decimal import Decimal
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

class ContiguousRichnessReaderTests(unittest.TestCase):
    def test_exact_receipt_and_chart_contract(self):
        data = json.loads((ROOT / "assets/bely-tolstoy-windows-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        base = json.loads((ROOT / "assets/bely-tolstoy-richness-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        self.assertEqual(data["compatibility_status"], "extension")
        for field in ("m2_parity_admissible", "source_text_included", "per_form_data_included", "per_window_data_included"):
            self.assertIs(data[field], False)
        self.assertEqual(data["provenance"]["ci_json_sha256"], "1bb50cb5cd74f2e5e145913af7258d1b3c258fc3d697754f28e7cb45439dbd63")
        self.assertEqual(data["methodology"]["window_word_tokens"], 1000)
        self.assertEqual(data["methodology"]["window_step_tokens"], 1)
        for key in ("normalization_profile","vocabulary_profile"):
            self.assertEqual(data["methodology"][key], base["methodology"][key])
        section = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8").split('id="contiguous-richness"',1)[1].split("</section>",1)[0]
        self.assertIn('href="./assets/bely-tolstoy-windows-diagnostic.json" download', section)
        self.assertIn("M2: 0/5", section)
        self.assertNotIn("<script", section)
        self.assertEqual(section.count('aria-hidden="true"'),4)
        for w, b, side, exact in zip(data["works"], base["works"], ("left","right"), ((87237,51674019,403,700),(70922,47156771,591,761)), strict=True):
            for key, value in b.items():
                self.assertEqual(w[key], value)
            self.assertEqual(tuple(w[k] for k in ("window_count","sum_distinct_forms","min_distinct_forms","max_distinct_forms")),exact)
            self.assertEqual(w["window_count"],w["word_tokens"]-999)
            self.assertEqual(w["mean_distinct_forms"],round(Decimal(w["sum_distinct_forms"])/w["window_count"],6))
            self.assertEqual(w["expected_distinct_forms"],base["rows"][1][side+"_expected_distinct_forms"])
            fig = section.split('data-window-work="'+w["id"]+'"',1)[1].split("</figure>",1)[0]
            for field in ("expected_distinct_forms","mean_distinct_forms"):
                label,width = re.search('data-window-metric="'+field+r'">([^<]+)</strong></p><div class="lex-meter" aria-hidden="true"><span style="width:([0-9.]+)%',fig).groups()
                self.assertEqual(Decimal(label.replace(",", ".")),w[field])
                self.assertEqual(Decimal(width),round(w[field]/10,6))
            for field in ("window_count","min_distinct_forms","max_distinct_forms"):
                self.assertIn('data-window-metric="'+field+'">'+str(w[field])+'</strong>',fig)
