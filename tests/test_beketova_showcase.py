from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scriptorium.beketova_showcase import (
    COMPLETE_SHOWCASE_VERSION, SHOWCASE_METRICS, SHOWCASE_VERSION,
    _compact_projection, build_showcase,
)
from scriptorium.metrics import METRIC_DEFINITIONS, analyze_deterministic_metrics


ROOT = Path(__file__).resolve().parents[1]
REVISION_MANIFEST = ROOT / "corpus/candidates/source-edition-traces/verne-children-captain-grant-beketova-ru.revision.json"
BODY_MANIFEST = ROOT / "corpus/candidates/source-edition-traces/verne-children-captain-grant-beketova-ru.body.json"


class BeketovaShowcaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.revision = json.loads(REVISION_MANIFEST.read_text(encoding="utf-8"))
        cls.body = json.loads(BODY_MANIFEST.read_text(encoding="utf-8"))
        cls.fixture = (
            "Глава первая. Это длинная строка повествования с несколькими словами.\n\n"
            "— Добрый день! — сказал путешественник. — Куда мы идём?\n\n"
            "Ответ последовал сразу, и путь продолжился. " * 2500
        )

    def test_builds_source_free_showcase_with_closed_parity_gate(self) -> None:
        artifact = build_showcase(
            self.revision,
            self.body,
            body_loader=lambda _: self.fixture,
            enforce_canonical_body=False,
        )
        self.assertEqual(SHOWCASE_VERSION, artifact["showcase_version"])
        self.assertFalse(artifact["source_text_committed"])
        self.assertEqual(len(SHOWCASE_METRICS), len(artifact["metrics"]))
        self.assertTrue(artifact["gates"]["showcase_ready"])
        self.assertEqual("unknown", artifact["gates"]["fantlab_source_edition_match"])
        self.assertFalse(artifact["gates"]["gate_ready"])
        self.assertFalse(artifact["gates"]["m2_parity_admissible"])
        self.assertEqual(0, artifact["gates"]["m2_weight"])
        self.assertFalse(artifact["interpretation"]["fantlab_comparison_performed"])

    def test_complete_receipt_preserves_compact_and_unknowns(self) -> None:
        kwargs = dict(body_loader=lambda _: self.fixture, enforce_canonical_body=False)
        complete = build_showcase(self.revision, self.body, complete=True, **kwargs)
        compact = build_showcase(self.revision, self.body, **kwargs)
        self.assertEqual(
            json.dumps(compact, ensure_ascii=False, indent=2),
            json.dumps(_compact_projection(complete), ensure_ascii=False, indent=2),
        )
        self.assertEqual(COMPLETE_SHOWCASE_VERSION, complete["showcase_version"])
        self.assertEqual(29, len(complete["metrics"]))
        self.assertEqual(set(METRIC_DEFINITIONS), {row["metric_id"] for row in complete["metrics"]})
        expected_missing = {
            "fantlab.vocabulary.active_dictionary",
            "fantlab.vocabulary.active_nondictionary",
            "fantlab.vocabulary.uasz_3000",
            "fantlab.vocabulary.uasz_10000",
            "fantlab.vocabulary.uasz_100000",
        }
        actual = analyze_deterministic_metrics(self.fixture)["metrics"]
        self.assertEqual(expected_missing, {
            row["metric_id"] for row in complete["metrics"] if row["measurement_status"] == "NOT_RUN"
        })
        for row in complete["metrics"]:
            metric_id = row["metric_id"]
            self.assertEqual(actual[metric_id]["value"], row["value"])
            self.assertEqual(actual[metric_id]["unit"], row["unit"])
            self.assertEqual(actual[metric_id]["compatibility_status"], row["compatibility_status"])
        self.assertTrue(any(row["value"] == 0 and row["measurement_status"] == "measured"
                            for row in complete["metrics"]))
        self.assertNotIn("путешественник", json.dumps(complete, ensure_ascii=False))
        self.assertFalse(complete["gates"]["m2_parity_admissible"])

    def test_complete_receipt_refuses_wrong_availability_and_body(self) -> None:
        for metric_id, value in (
            ("fantlab.vocabulary.active_dictionary", 0),
            ("fantlab.punctuation.semicolon.per_1000_words", None),
        ):
            actual = analyze_deterministic_metrics(self.fixture)
            actual["metrics"][metric_id]["value"] = value
            with patch("scriptorium.beketova_showcase.analyze_deterministic_metrics", return_value=actual):
                with self.assertRaises(ValueError):
                    build_showcase(self.revision, self.body, body_loader=lambda _: self.fixture,
                                   enforce_canonical_body=False, complete=True)
        with self.assertRaisesRegex(ValueError, "frozen Beketova body identity drift"):
            build_showcase(self.revision, self.body, body_loader=lambda _: self.fixture, complete=True)

    def test_serialization_contains_no_fixture_prose(self) -> None:
        artifact = build_showcase(
            self.revision,
            self.body,
            body_loader=lambda _: self.fixture,
            enforce_canonical_body=False,
        )
        serialized = json.dumps(artifact, ensure_ascii=False).lower()
        for leaked in ("путешественник", "куда мы идём", "wikitext", "literary_text", "source_prose"):
            self.assertNotIn(leaked, serialized)

    def test_body_manifest_drift_fails_closed(self) -> None:
        corrupted = deepcopy(self.body)
        corrupted["literary_body_identity"]["raw_sha256"] = "not-a-sha256"
        with self.assertRaisesRegex(ValueError, "raw_sha256"):
            build_showcase(
                self.revision,
                corrupted,
                body_loader=lambda _: self.fixture,
                enforce_canonical_body=False,
            )

    def test_canonical_guard_rejects_fixture_body(self) -> None:
        with self.assertRaisesRegex(ValueError, "frozen Beketova body identity drift"):
            build_showcase(self.revision, self.body, body_loader=lambda _: self.fixture)


if __name__ == "__main__":
    unittest.main()
