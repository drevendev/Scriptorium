"""Pin the accepted aggregate receipt and its exact, no-JS Reader projection."""
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SamginReaderTests(unittest.TestCase):
    def test_exact_receipt_and_scientific_boundary(self):
        raw = (ROOT / "assets/klim-samgin-diagnostic.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "7e7f63fef23f71937df93f2e53cdc9adb41a7c13909b70b7c36a4676ad7c2de0")
        r = json.loads(raw, parse_float=Decimal)
        self.assertFalse(r["source_text_included"])
        self.assertFalse(r["source_text_committed"])
        self.assertFalse(r["gates"]["m2_parity_admissible"])
        self.assertEqual(r["gates"]["m2_weight"], 0)
        self.assertEqual(r["gates"]["fantlab_source_edition_match"], "unknown")
        self.assertFalse(r["gates"]["historical_render_equivalence_proven"])
        self.assertEqual(r["body_identity"]["character_count_including_spaces"], 3810618)
        rows = r["metric_rows"]
        self.assertEqual(len({x["metric_id"] for x in rows}), 29)
        self.assertEqual(sum(x["actual"] is None for x in rows), 5)
        self.assertEqual(sum(x["fantlab_display"] is None for x in rows), 1)
        for x in rows:
            d = x["actual_minus_fantlab_display_decimal"]
            if x["actual"] is None or x["fantlab_display"] is None:
                self.assertIsNone(d)
            else:
                self.assertEqual(Decimal(x["actual"]) - Decimal(x["fantlab_display"]), Decimal(d))

    def test_static_table_exactly_matches_receipt(self):
        r = json.loads((ROOT / "assets/klim-samgin-diagnostic.json").read_text(encoding="utf-8"), parse_float=Decimal)
        html = (ROOT / "klim-samgin.html").read_text(encoding="utf-8")
        rows = re.findall(r'<tr data-metric="([^"]+)">(.*?)</tr>', html)
        self.assertEqual(len(rows), 29)
        for (key, markup), row in zip(rows, r["metric_rows"]):
            self.assertEqual(key, row["metric_id"])
            for field, attr in (("actual", "actual"), ("reference", "fantlab_display"), ("delta", "actual_minus_fantlab_display_decimal")):
                val = row[attr]
                expected = "Нет данных" if val is None else str(val)
                self.assertIn(f'<td data-field="{field}">{expected}</td>', markup)
        self.assertIn('href="./assets/klim-samgin-diagnostic.json" download', html)
        self.assertIn('href="./klim-samgin.html"', (ROOT / "index.html").read_text(encoding="utf-8"))
