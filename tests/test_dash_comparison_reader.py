"""Source-free dash Reader projection, not a parity test."""
import json
from html.parser import HTMLParser
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class Rates(HTMLParser):
    def __init__(self):
        super().__init__()
        self.work = None
        self.values = {}
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "data-work" in d:
            self.work = d["data-work"]
        if "data-rate" in d:
            key = (self.work, d["data-rate"])
            if key in self.values:
                raise ValueError("duplicate rate")
            self.values[key] = float(d["data-value"])

class DashReaderTests(unittest.TestCase):
    def test_pins_and_counts(self):
        d = json.loads((ROOT / "assets/four-work-dash-diagnostic.json").read_text())
        self.assertEqual(d["status"], "DIAGNOSTIC_ONLY")
        for key in ("source_text_included", "m2_parity_admissible", "corpus_admission"):
            self.assertIs(d[key], False)
        self.assertEqual(d["fantlab_input_identity"], "UNKNOWN")
        self.assertEqual([(w["id"], w["word_count"], w["counted_dash_total"], w["paragraph_leading"], w["between_alnum"], w["whitespace_adjacent"], w["other"], w["excluded_lexical_ascii_hyphens"]) for w in d["works"]],
          [("anna",269358,10934,4434,0,6499,1,1611),("samgin",558916,34516,13173,0,21328,15,5770),("silver",88236,3341,1106,0,2233,2,1526),("hyperboloid",71921,3162,1290,1,1868,3,607)])
        for w in d["works"]:
            self.assertEqual(sum(w[k] for k in ("paragraph_leading","between_alnum","whitespace_adjacent","other")), w["counted_dash_total"])
            for profile, n in (("native",w["word_count"]),("displayed_word_sensitivity",w["fantlab"]["word_count"])):
                r=w[profile]
                self.assertEqual(r["words"],n)
                for key,count in (("all",w["counted_dash_total"]),("nonleading",w["counted_dash_total"]-w["paragraph_leading"])):
                    self.assertAlmostEqual(r[key],count*1000/n)
                    gap=r[key]-w["fantlab"]["dash_per_1000_words"]
                    self.assertAlmostEqual(r[key+"_signed_gap"],gap)
                    self.assertAlmostEqual(r[key+"_absolute_gap"],abs(gap))
            for digest in (w["body_sha256"],w["evidence"]["zip_sha256"],w["evidence"]["member_sha256"]):
                self.assertRegex(digest,r"^[0-9a-f]{64}$")
    def test_chart_and_entry(self):
        d=json.loads((ROOT/"assets/four-work-dash-diagnostic.json").read_text())
        page=(ROOT/"dash-comparison.html").read_text()
        p=Rates()
        p.feed(page)
        expected={}
        for w in d["works"]:
            for key,v in (("all",w["native"]["all"]),("nonleading",w["native"]["nonleading"]),("reference",w["fantlab"]["dash_per_1000_words"])):
                expected[w["id"],key]=v
        self.assertEqual(p.values,expected)
        self.assertNotIn("<script",page)
        self.assertIn("M2: 0/5",page)
        self.assertIn('href="./dash-comparison.html"',(ROOT/"index.html").read_text())

    def test_complete_csv_projection(self):
        import csv
        import io

        # Preserve numeric lexemes from the reviewed JSON, not rounded floats.
        source = (ROOT / "assets/four-work-dash-diagnostic.json").read_text(encoding="utf-8")
        d = json.loads(source, parse_float=str, parse_int=str)
        common = ["status","source_text_included","corpus_admission","m2_parity_admissible","fantlab_input_identity","normalization_profile","punctuation_profile","position_policy","unit"]
        fields = ["id","title","author","scope","body_sha256","characters_including_spaces","word_count","counted_dash_total","paragraph_leading","between_alnum","whitespace_adjacent","other","excluded_lexical_ascii_hyphens"]
        groups = {"fantlab":["url","analysis_date","word_count","dash_per_1000_words"],"native":["words","all","nonleading","all_signed_gap","nonleading_signed_gap","all_absolute_gap","nonleading_absolute_gap"],"displayed_word_sensitivity":["words","all","nonleading","all_signed_gap","nonleading_signed_gap","all_absolute_gap","nonleading_absolute_gap"],"evidence":["pr","run","id","head","zip_sha256","member","member_sha256"]}
        header = ["schema_version", "source_schema_version", *common, *fields]
        header += [f"{group}_{key}" for group, keys in groups.items() for key in keys]
        self.assertEqual(len(header), len(set(header)))
        def cell(value):
            return str(value).lower() if isinstance(value, bool) else str(value)
        rows = [header]
        for w in d["works"]:
            row = ["scriptorium-four-work-dash-csv-v1", d["schema_version"]]
            row += [cell(d[key]) for key in common]
            row += [cell(w[key]) for key in fields]
            row += [cell(w[group][key]) for group, keys in groups.items() for key in keys]
            rows.append(row)
        expected = io.StringIO(newline="")
        csv.writer(expected, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
        actual = (ROOT / "assets/four-work-dash-diagnostic.csv").read_bytes()
        self.assertEqual(actual, expected.getvalue().encode("utf-8"))
        self.assertEqual(len(rows), 5)
        self.assertIn('href="./assets/four-work-dash-diagnostic.csv" download', (ROOT / "dash-comparison.html").read_text(encoding="utf-8"))
