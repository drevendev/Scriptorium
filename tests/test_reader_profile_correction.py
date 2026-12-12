"""Keep the old numbers and explicitly correct their provenance in a new export."""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium.reader_profile_correction import (
    ANNA_EVIDENCE, ANNA_SOURCE, EXPANDED, LEGACY, PINNED, SCHEMA,
    correct_catalog, git_blob, main,
)

ROOT = Path(__file__).resolve().parents[1]


def rows(raw):
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))


class ReaderProfileCorrectionTests(unittest.TestCase):
    def test_exact_bundled_catalogues(self):
        for path, total in ((LEGACY, 298), (EXPANDED, 316)):
            with self.subTest(path=path):
                raw = (ROOT / path).read_bytes()
                before = rows(raw)
                after = rows(correct_catalog(raw))
                self.assertEqual(len(after), total)
                self.assertEqual(correct_catalog(raw), correct_catalog(raw))
                self.assertEqual(sum(r["book_key"] == "anna" for r in after), 28)
                for old, new in zip(before, after, strict=True):
                    expected = dict(old, export_schema=SCHEMA,
                                    source_catalog_git_blob_sha1=git_blob(raw),
                                    profile_correction_evidence_url="")
                    if old["book_key"] == "anna":
                        expected.update(metrics_profile="scriptorium-metrics-v3",
                                        punctuation_profile="scriptorium-punctuation-v1",
                                        profile_correction_evidence_url=ANNA_EVIDENCE)
                    self.assertEqual(new, expected)
                with self.assertRaises(ValueError):
                    correct_catalog(raw + b"\n")
                self.assertEqual((ROOT / path).read_bytes(), raw)

    def test_historical_and_current_dash_counts_are_distinct(self):
        historical = json.loads((ROOT / "benchmarks/fantlab/work270306-wikisource-diagnostic.json").read_text())
        current = json.loads((ROOT / "assets/four-work-dash-diagnostic.json").read_text())
        anna = next(w for w in current["works"] if w["id"] == "anna")
        self.assertEqual(historical["evidence"]["scriptorium_revision"], ANNA_EVIDENCE.split("/")[6])
        self.assertEqual(historical["evidence"]["raw_sha256"], ANNA_SOURCE)
        self.assertEqual(anna["body_sha256"], ANNA_SOURCE)
        self.assertEqual(historical["metrics"]["fantlab.general.words"]["actual"], anna["word_count"])
        self.assertEqual(current["punctuation_profile"], "scriptorium-punctuation-v2")
        old = historical["metrics"]["fantlab.punctuation.dash.per_1000_words"]["actual"]
        self.assertEqual(old, 12545 * 1000 / anna["word_count"])
        self.assertEqual(anna["native"]["all"], 10934 * 1000 / anna["word_count"])
        self.assertEqual(12545 - anna["counted_dash_total"], anna["excluded_lexical_ascii_hyphens"])

    def test_synthetic_projection_and_create_only(self):
        header = ["export_schema", "book_key", "candidate_id", "source_sha256",
                  "metrics_profile", "punctuation_profile", "actual"]
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, lineterminator="\r\n")
        writer.writerow(header)
        for i in range(28):
            writer.writerow(["scriptorium-ru-metric-catalog-csv-v1", "anna",
                             "tolstoy-anna-karenina-ru", ANNA_SOURCE,
                             "scriptorium-metrics-v4", "scriptorium-punctuation-v2", str(i)])
        raw = stream.getvalue().encode("utf-8")
        with patch.dict(PINNED, {git_blob(raw): 28}, clear=True), tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / LEGACY
            path.parent.mkdir()
            path.write_bytes(raw)
            dest = root / "corrected.csv"
            args = ["--root", tmp, "--output", str(dest)]
            self.assertEqual(main(args), 0)
            result = dest.read_bytes()
            self.assertEqual([r["actual"] for r in rows(result)], [str(i) for i in range(28)])
            self.assertTrue(all(r["punctuation_profile"] == "scriptorium-punctuation-v1" for r in rows(result)))
            with self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(dest.read_bytes(), result)
            with self.assertRaises(ValueError):
                correct_catalog(raw.replace(b"anna", b"other"))


if __name__ == "__main__":
    unittest.main()
