"""Exact source-free branch Reader projection; no parity or new corpus admission."""
import csv
from decimal import Decimal
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import unittest

from scriptorium.metric_labels import METRIC_LABELS_RU
from scriptorium.metrics import METRIC_DEFINITIONS

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "assets/beketova-complete-diagnostic.json"
OLD = ROOT / "corpus/candidates/diagnostics/verne-children-captain-grant-beketova-ru.json"

class BeketovaCompleteReaderTests(unittest.TestCase):
    def test_exact_receipt_and_legacy_projection(self):
        raw = RECEIPT.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "c1d0a9905d34ecd27714ae2aa3d2c439714e80f8d33ce278ded3070505d2eb69")
        doc = json.loads(raw)
        old = json.loads(OLD.read_bytes())
        rows = {r["metric_id"]: r for r in doc["metrics"]}
        self.assertEqual(len(doc["metrics"]), 29)
        self.assertEqual(set(rows), set(METRIC_DEFINITIONS))
        for key in old:
            if key not in {"showcase_version", "metrics"}:
                self.assertEqual(doc[key], old[key], key)
        for row in old["metrics"]:
            self.assertEqual({k:v for k,v in rows[row["metric_id"]].items()
                              if k != "measurement_status"}, row)
        for key, row in rows.items():
            unit, _, status = METRIC_DEFINITIONS[key]
            self.assertEqual((row["unit"], row["compatibility_status"]), (unit,status))
        self.assertEqual(sum(r["measurement_status"] == "measured" for r in rows.values()), 24)
        self.assertEqual(sum(r["value"] is None for r in rows.values()), 5)
        self.assertEqual(rows["fantlab.punctuation.triple_exclamation.per_1000_words"]["value"], 0)
        self.assertFalse(doc["gates"]["m2_parity_admissible"])
        self.assertFalse(doc["interpretation"]["fantlab_comparison_performed"])

    def test_all_rows_in_html_and_csv(self):
        doc = json.loads(RECEIPT.read_bytes(), parse_float=Decimal)
        html = (ROOT / "beketova-complete.html").read_text("utf-8")
        with (ROOT / "assets/beketova-complete-diagnostic.csv").open(encoding="utf-8", newline="") as stream:
            exported = list(csv.DictReader(stream))
        self.assertEqual(len(exported),29)
        self.assertEqual(html.count('<tr data-metric="'),29)
        for row, out in zip(doc["metrics"],exported,strict=True):
            metric = row["metric_id"]
            value = "" if row["value"] is None else str(row["value"])
            self.assertEqual(out, {"metric_id":metric,"value":value,"unit":row["unit"],
                "compatibility_status":row["compatibility_status"],
                "measurement_status":row["measurement_status"]})
            rendered = html.split(f'<tr data-metric="{metric}">',1)[1].split("</tr>",1)[0]
            self.assertIn(escape(METRIC_LABELS_RU[metric]),rendered)
            self.assertIn(f'<td data-field="actual">{value or "—"}</td>',rendered)
            self.assertIn(f'<td data-field="status">{row["measurement_status"]}</td>',rendered)
        self.assertEqual(html.count('<td data-field="actual">—</td>'),5)
        self.assertIn('href="./beketova-complete.html"',(ROOT / "index.html").read_text("utf-8"))
