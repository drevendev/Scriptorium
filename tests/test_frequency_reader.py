"""Source-free frequency projection from exact #921 replay."""
import csv
import io
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSET = "bely-tolstoy-frequency-diagnostic.json"

class FrequencyReaderTests(unittest.TestCase):
    def test_exact_counts_and_identity(self):
        data = json.loads((ROOT / "assets" / ASSET).read_text(encoding="utf-8"))
        baseline = json.loads((ROOT / "assets/bely-tolstoy-richness-diagnostic.json").read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(data["corpus_admission"], "NOT_VERIFIED")
        self.assertEqual(data["fantlab_analyzer_input_match"], "UNKNOWN")
        for flag in ("source_text_included", "per_form_data_included", "m2_parity_admissible"):
            self.assertIs(data[flag], False)
        self.assertEqual(data["provenance"]["ci_json_sha256"], "4b99950116dc869924bc7bab22204bd1f663ce250902c976261c79e045573fb9")
        self.assertEqual(data["methodology"]["profile"], "scriptorium-lexical-frequency-bands-v1")
        expected = [[[14921,14921],[3460,6920],[2616,9524],[874,6558],[836,50313]],[[13502,13502],[3273,6546],[2451,8913],[898,6730],[734,36230]]]
        for w, source, counts in zip(data["works"], baseline["works"], expected, strict=True):
            for field in ("id", "edition_id", "revision_id", "normalized_sha256", "raw_sha256", "characters_including_spaces", "word_tokens", "distinct_forms"):
                self.assertEqual(w[field], source[field])
            self.assertEqual([r["occurrences_per_form"] for r in w["bands"]], ["1","2","3-5","6-10","11+"])
            self.assertEqual([[r["distinct_forms"], r["word_tokens"]] for r in w["bands"]], counts)
            self.assertEqual(sum(r["distinct_forms"] for r in w["bands"]), w["distinct_forms"])
            self.assertEqual(sum(r["word_tokens"] for r in w["bands"]), w["word_tokens"])
            for row, (lower, upper) in zip(w["bands"], ((1,1),(2,2),(3,5),(6,10),(11,None)), strict=True):
                self.assertEqual(set(row), {"occurrences_per_form","distinct_forms","word_tokens","type_share_percent","token_share_percent"})
                t, n = row["distinct_forms"], row["word_tokens"]
                self.assertGreaterEqual(n, lower*t)
                if upper is not None:
                    self.assertLessEqual(n, upper*t)
                self.assertEqual(row["type_share_percent"], round(100*t/w["distinct_forms"],6))
                self.assertEqual(row["token_share_percent"], round(100*n/w["word_tokens"],6))

    def test_static_projection(self):
        html = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8")
        self.assertIn('href="#frequency-bands"', html)
        section = html.split('id="frequency-bands"',1)[1].split("</section>",1)[0]
        self.assertIn('href="./assets/' + ASSET + '" download', section)
        self.assertEqual(section.count("data-frequency-work="),20)
        self.assertIn("NOT_VERIFIED",section)
        self.assertIn("UNKNOWN",section)

    def test_public_csv_exact_replay(self):
        data = json.loads((ROOT / "assets" / ASSET).read_text(encoding="utf-8"))
        path = ROOT / "assets/bely-tolstoy-frequency-diagnostic.csv"
        header = ["work_id","title","edition_id","revision_id","minimum_occurrences","maximum_occurrences","distinct_forms","word_tokens","type_share_percent","token_share_percent","total_distinct_forms","total_word_tokens","characters_including_spaces","normalized_sha256","raw_sha256","profile","normalization_profile","vocabulary_profile","status","compatibility_status","corpus_admission","fantlab_analyzer_input_match","m2_parity_admissible","source_pr","ci_json_sha256"]
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        for work in data["works"]:
            for row, (lower, upper) in zip(work["bands"], ((1,1),(2,2),(3,5),(6,10),(11,None)), strict=True):
                writer.writerow([
                    work["id"], work["title"], work["edition_id"], work["revision_id"],
                    lower, upper, row["distinct_forms"], row["word_tokens"],
                    f"{row['type_share_percent']:.6f}", f"{row['token_share_percent']:.6f}",
                    work["distinct_forms"], work["word_tokens"], work["characters_including_spaces"],
                    work["normalized_sha256"], work["raw_sha256"],
                    data["methodology"]["profile"], data["methodology"]["normalization_profile"],
                    data["methodology"]["vocabulary_profile"], data["status"], data["compatibility_status"],
                    data["corpus_admission"], data["fantlab_analyzer_input_match"],
                    str(data["m2_parity_admissible"]).lower(), data["provenance"]["source_pr"],
                    data["provenance"]["ci_json_sha256"],
                ])
        actual = path.read_bytes()
        self.assertEqual(actual, stream.getvalue().encode("utf-8"))
        rows = list(csv.DictReader(io.StringIO(actual.decode("utf-8"))))
        self.assertEqual(len(rows), 10)
        self.assertEqual([r["maximum_occurrences"] for r in rows], ["1","2","5","10",""] * 2)
        for row in rows:
            self.assertTrue(all(not v.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) for v in row.values()))
        html = (ROOT / "lexical-pairs.html").read_text(encoding="utf-8")
        section = html.split('id="frequency-bands"',1)[1].split("</section>",1)[0]
        self.assertIn('href="./assets/bely-tolstoy-frequency-diagnostic.csv" download', section)
