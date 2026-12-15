"""Logical CSV records preserve multiline dictionary provenance (issue #814)."""
from __future__ import annotations

import csv
import io
import unittest

from scriptorium.analyze import build_local_analysis, render_csv


COLUMNS = (
    "metric_id", "value", "unit", "status", "definition_evidence", "raw_count",
    "csv_schema_version", "metric_contract_id", "raw_sha256", "normalized_sha256",
    "scriptorium_revision", "normalization_profile", "metrics_profile", "dialogue_profile",
    "vocabulary_profile", "punctuation_profile", "dictionary_profile", "dictionary_sha256",
)
TEXT = "Кот, кот! — Тихо.".encode("utf-8")


class MultilineDictionaryCsvTests(unittest.TestCase):
    def test_dictionary_profile_round_trips_in_every_logical_record(self):
        for newline in ("\n", "\r\n"):
            with self.subTest(newline=repr(newline)):
                profile = f'Словарь, "тест"{newline}версия'
                artifact = build_local_analysis(
                    TEXT, dictionary_words=["кот"], dictionary_profile=profile,
                )
                raw = render_csv(artifact).encode("utf-8")
                reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
                rows = list(reader)
                self.assertEqual(tuple(reader.fieldnames), COLUMNS)
                self.assertEqual([row["metric_id"] for row in rows], sorted(artifact["metrics"]))
                self.assertEqual(len(rows), 29)
                dictionary = artifact["analyzer"]["dependencies"]["vocabulary_dictionary"]
                for row in rows:
                    self.assertEqual(tuple(row), COLUMNS)
                    self.assertNotIn(None, row.values())
                    self.assertEqual(row["dictionary_profile"], profile)
                    self.assertEqual(row["dictionary_sha256"], dictionary["normalized_lexemes_sha256"])
                self.assertGreater(len(raw.splitlines()), 30)

    def test_declared_dictionary_without_profile_is_rejected(self):
        artifact = build_local_analysis(TEXT, dictionary_words=["кот"], dictionary_profile="fixture")
        del artifact["analyzer"]["dependencies"]["vocabulary_dictionary"]["profile"]
        with self.assertRaisesRegex(ValueError, "invalid dictionary provenance"):
            render_csv(artifact)


if __name__ == "__main__":
    unittest.main()
