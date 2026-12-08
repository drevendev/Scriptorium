"""Byte-exact public dispersion CSV projection of the accepted JSON."""
import csv
from decimal import Decimal
import io
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSET = "assets/four-work-window-dispersion.csv"
WORK = ["id","title","edition_id","revision_id","raw_sha256","normalized_sha256","characters_including_spaces","word_tokens","distinct_forms","window_count","sum_distinct_forms","sum_squared_distinct_forms","min_distinct_forms","max_distinct_forms","mean_distinct_forms","expected_distinct_forms","population_sd_distinct_forms"]
GLOBAL = ["schema_version","status","compatibility_status","corpus_admission","fantlab_analyzer_input_match","m2_parity_admissible","source_text_included","per_form_data_included","per_window_data_included"]
METHOD = ["profile","normalization_profile","vocabulary_profile","window_word_tokens","window_step_tokens","policy","dispersion_profile","unit","formula"]
PROV = ["source_pr","source_commit","reviewed_merge_commit"]
REPLAY = ["pair","ci_run_id","ci_job_id","ci_artifact_id","provider_zip_sha256"]
COLUMNS = WORK + GLOBAL + METHOD + PROV + REPLAY
PAIR = {"grin-road-nowhere":"grin","grin-running-waves":"grin","bely-silver-dove":"bely-tolstoy","tolstoy-hyperboloid-garin":"bely-tolstoy"}


class WindowDispersionCSVTests(unittest.TestCase):
    def test_exact_projection(self):
        data = json.loads((ROOT / "assets/four-work-window-dispersion.json").read_text(
            encoding="utf-8"), parse_float=Decimal)
        self.assertEqual(len(data["works"]), 4)
        self.assertEqual(set(PAIR), {w["id"] for w in data["works"]})
        out = io.StringIO(newline="")
        writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        for work in data["works"]:
            self.assertEqual(set(work) - {"revision_id"}, set(WORK) - {"revision_id"})
            row = {**work, "revision_id": work.get("revision_id", "NOT_RECORDED")}
            row.update({key: data[key] for key in GLOBAL})
            row.update({key: data["methodology"][key] for key in METHOD})
            row.update({key: data["provenance"][key] for key in PROV})
            matches = [r for r in data["provenance"]["replays"] if r["pair"] == PAIR[work["id"]]]
            self.assertEqual(len(matches), 1)
            row.update({key: matches[0][key] for key in REPLAY})
            # JSON booleans use lowercase in the machine-readable CSV.
            row = {key: str(value).lower() if isinstance(value, bool) else str(value)
                   for key, value in row.items()}
            self.assertTrue(all(not value.startswith(("=", "+", "-", "@", "\t", "\r"))
                                for value in row.values()))
            writer.writerow(row)
        actual = (ROOT / ASSET).read_bytes()
        self.assertEqual(actual, out.getvalue().encode("utf-8"))
        self.assertIn('href="./' + ASSET + '" download',
                      (ROOT / "lexical-pairs.html").read_text(encoding="utf-8"))

    def test_missing_revision_is_not_zero(self):
        with (ROOT / ASSET).open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([r["revision_id"] for r in rows],
                         ["NOT_RECORDED", "NOT_RECORDED", "5588003", "5014458"])
        self.assertTrue(all(r["corpus_admission"] == "NOT_VERIFIED"
                            and r["m2_parity_admissible"] == "false" for r in rows))
