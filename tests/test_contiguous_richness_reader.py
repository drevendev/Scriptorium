"""Exact source-free #706 and #708 Reader projections."""
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

class ContiguousRichnessReaderTests(unittest.TestCase):
    def test_cross_receipt_and_chart_contract(self):
        self.check_pair("bely-tolstoy", "1bb50cb5cd74f2e5e145913af7258d1b3c258fc3d697754f28e7cb45439dbd63", ((87237,51674019,403,700),(70922,47156771,591,761)))

    def test_grin_receipt_and_chart_contract(self):
        self.check_pair("grin", "99a5e852ea1ab7adafa105fb1e5e00b4d27add343651ab68443bf26c5d5d9fe8", ((64073,40751316,557,715),(54779,33869889,509,722)))

    def check_pair(self, pair, source_digest, expected):
        data = json.loads((ROOT / f"assets/{pair}-windows-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        base = json.loads((ROOT / f"assets/{pair}-richness-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        self.assertEqual(data["compatibility_status"], "extension")
        for field in ("m2_parity_admissible", "source_text_included", "per_form_data_included", "per_window_data_included"):
            self.assertIs(data[field], False)
        self.assertEqual(data["provenance"]["ci_json_sha256"], source_digest)
        self.assertEqual(data["methodology"]["window_word_tokens"], 1000)
        self.assertEqual(data["methodology"]["window_step_tokens"], 1)
        for key in ("normalization_profile","vocabulary_profile"):
            self.assertEqual(data["methodology"][key], base["methodology"][key])
        section = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8").split('id="contiguous-richness"',1)[1].split("</section>",1)[0]
        self.assertIn(f'href="./assets/{pair}-windows-diagnostic.json" download', section)
        self.assertIn("M2: 0/5", section)
        self.assertNotIn("<script", section)
        self.assertEqual(section.count('aria-hidden="true"'),8)
        self.assertEqual(section.count('data-window-work='),4)
        self.assertNotIn("не измерялись", section)
        for w, b, side, exact in zip(data["works"], base["works"], ("left","right"), expected, strict=True):
            for key, value in b.items():
                self.assertEqual(w[key], value)
            self.assertEqual(tuple(w[k] for k in ("window_count","sum_distinct_forms","min_distinct_forms","max_distinct_forms")),exact)
            self.assertEqual(w["window_count"],w["word_tokens"]-999)
            self.assertLessEqual(w["min_distinct_forms"] * w["window_count"], w["sum_distinct_forms"])
            self.assertLessEqual(w["sum_distinct_forms"], w["max_distinct_forms"] * w["window_count"])
            self.assertEqual(w["mean_distinct_forms"],round(Decimal(w["sum_distinct_forms"])/w["window_count"],6))
            self.assertEqual(w["expected_distinct_forms"],base["rows"][1][side+"_expected_distinct_forms"])
            fig = section.split('data-window-work="'+w["id"]+'"',1)[1].split("</figure>",1)[0]
            for field in ("expected_distinct_forms","mean_distinct_forms"):
                label,width = re.search('data-window-metric="'+field+r'">([^<]+)</strong></p><div class="lex-meter" aria-hidden="true"><span style="width:([0-9.]+)%',fig).groups()
                self.assertEqual(Decimal(label.replace(",", ".")),w[field])
                self.assertEqual(Decimal(width),round(w[field]/10,6))
            for field in ("window_count","min_distinct_forms","max_distinct_forms"):
                self.assertIn('data-window-metric="'+field+'">'+str(w[field])+'</strong>',fig)
            # Same reported six-decimal observations as the private random baseline.
            with localcontext() as context:
                context.prec = 40
                context.rounding = ROUND_HALF_EVEN
                delta = w["mean_distinct_forms"] - w["expected_distinct_forms"]
                percent = round(100 * delta / w["expected_distinct_forms"], 6)
            for field, value in (("mean_minus_expected_forms", delta),
                                 ("mean_minus_expected_percent", percent)):
                label, = re.findall('data-window-metric="' + field + r'">([^<]+)</strong>', fig)
                self.assertEqual(Decimal(label.replace("−", "-").replace(",", ".")), value)
                self.assertEqual(label, format(value, "+.6f").replace("-", "−").replace(".", ","))

    def test_population_dispersion_projection(self):
        data = json.loads((ROOT / "assets/four-work-window-dispersion.json").read_text(encoding="utf-8"), parse_float=Decimal)
        self.assertEqual(data["schema_version"], "scriptorium-four-work-window-dispersion-reader-v1")
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["compatibility_status"], "extension")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        for field in ("m2_parity_admissible", "source_text_included", "per_form_data_included", "per_window_data_included"):
            self.assertIs(data[field], False)
        self.assertEqual(data["methodology"]["dispersion_profile"], "scriptorium-window-population-dispersion-v1")
        self.assertEqual(data["methodology"]["window_word_tokens"], 1000)
        self.assertEqual(data["methodology"]["window_step_tokens"], 1)
        self.assertEqual(data["provenance"]["source_pr"], 739)
        self.assertEqual(data["provenance"]["source_commit"], "63d237da74d8f69736000ab0f3fd66310dcbe471")
        self.assertEqual(data["provenance"]["reviewed_merge_commit"], "b6c746ae21117312d79bf45d7614cbc8d9a0b262")
        prior = []
        for pair in ("grin", "bely-tolstoy"):
            prior.extend(json.loads((ROOT / f"assets/{pair}-windows-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)["works"])
        html = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8")
        section = html.split('id="window-dispersion"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="#window-dispersion"', html)
        self.assertIn('href="./assets/four-work-window-dispersion.json" download', section)
        self.assertIn("M2: 0/5", section)
        self.assertIn("Окна зависимы", section)
        self.assertNotIn("<script", section)
        self.assertEqual(section.count('data-dispersion-work='), 4)
        self.assertEqual(sum(w["window_count"] for w in data["works"]), 277011)
        for w, old, Q in zip(data["works"], prior, (25972632580, 21021074085, 30778864921, 31412745669), strict=True):
            self.assertEqual(set(w), set(old) | {"sum_squared_distinct_forms", "population_sd_distinct_forms"})
            self.assertEqual({key: w[key] for key in old}, old)
            n, S = w["window_count"], w["sum_distinct_forms"]
            self.assertEqual(w["sum_squared_distinct_forms"], Q)
            self.assertEqual((Q-S) % 2, 0)
            self.assertGreaterEqual(n*Q, S*S)
            self.assertLessEqual(Q, (w["min_distinct_forms"]+w["max_distinct_forms"])*S-n*w["min_distinct_forms"]*w["max_distinct_forms"])
            with localcontext() as ctx:
                ctx.prec = 60
                ctx.rounding = ROUND_HALF_EVEN
                sd = (Decimal(n*Q-S*S).sqrt()/n).quantize(Decimal("0.000001"))
            self.assertEqual(w["population_sd_distinct_forms"], sd)
            label, width = re.search('data-dispersion-work="'+w["id"]+r'">([^<]+)</strong></p><div class="lex-meter" aria-hidden="true"><span style="width:([0-9.]+)%', section).groups()
            self.assertEqual(Decimal(label.replace(",", ".")), sd)
            self.assertEqual(Decimal(width), 2*sd)
