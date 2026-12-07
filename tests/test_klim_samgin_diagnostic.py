"""Offline regressions for the source-bound Klim diagnostic."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium import klim_samgin_diagnostic as diagnostic
from scriptorium import klim_samgin_literary_body_impl as impl
from scriptorium.metrics import analyze_deterministic_metrics

ROOT = Path(__file__).resolve().parents[1] / "corpus/candidates/source-edition-traces"
PREFIX = "gorky-klim-samgin-ru."


def load(suffix):
    return json.loads((ROOT / (PREFIX + suffix + ".json")).read_text(encoding="utf-8"))


class KlimDiagnosticTests(unittest.TestCase):
    def test_reference_and_null_semantics(self):
        rows = diagnostic._rows(analyze_deterministic_metrics("Кот, пёс. Кот."))
        by_id = {row["metric_id"]: row for row in rows}
        self.assertEqual(len(rows), 29)
        self.assertEqual(sum(row["fantlab_display"] is not None for row in rows), 28)
        self.assertEqual(by_id["fantlab.general.words"]["actual"], 3)
        self.assertEqual(by_id["fantlab.general.words"]["actual_minus_fantlab_display_decimal"], "-531189")
        self.assertIsNone(by_id["scriptorium.general.sentences"]["fantlab_display"])
        for key in diagnostic.UNBOUND:
            self.assertIsNone(by_id[key]["actual"])
            self.assertIsNone(by_id[key]["actual_minus_fantlab_display_decimal"])
            self.assertEqual(by_id[key]["result"], "NOT_RUN_DICTIONARY_UNBOUND")
        self.assertEqual(by_id["fantlab.punctuation.triple_exclamation.per_1000_words"]["fantlab_display"], "0.00")
        self.assertEqual(by_id["fantlab.punctuation.triple_exclamation.per_1000_words"]["result"], "DIAGNOSTIC_SOURCE_UNMATCHED")
        self.assertNotIn("Кот", json.dumps(rows, ensure_ascii=False))

    def test_bad_inventory_and_unbound_value_refused(self):
        report = analyze_deterministic_metrics("Кот.")
        bad = copy.deepcopy(report)
        del bad["metrics"]["fantlab.general.words"]
        with self.assertRaises(ValueError):
            diagnostic._rows(bad)
        bad = copy.deepcopy(report)
        bad["metrics"]["fantlab.vocabulary.active_dictionary"]["value"] = 0
        with self.assertRaises(ValueError):
            diagnostic._rows(bad)

    def test_pin_and_rights_refused_before_replay(self):
        manifest = load("literary-body")
        diagnostic._check_pin(manifest)
        wrong = copy.deepcopy(manifest)
        wrong["composite_identity"]["raw_sha256"] = "0" * 64
        revisions = [load(f"part{part}.revision") for part in range(1, 5)]
        dependency = load("part2-part2.revision")
        with patch.object(diagnostic, "_replay_verified_body") as replay:
            with self.assertRaises(ValueError):
                diagnostic.build_diagnostic(revisions, dependency, {}, {}, {}, {}, wrong)
            wrong_rights = copy.deepcopy(revisions)
            wrong_rights[0]["legal_basis"] = "unknown"
            with self.assertRaises(ValueError):
                diagnostic.build_diagnostic(wrong_rights, dependency, {}, {}, {}, {}, manifest)
            replay.assert_not_called()

    def test_replay_drift_precedes_body_return(self):
        manifest = load("literary-body")
        wrong = copy.deepcopy(manifest)
        wrong["research_date"] = "2000-01-01"
        with patch.object(impl, "_build_manifest_and_body", return_value=(wrong, "synthetic")):
            with self.assertRaisesRegex(ValueError, "identity drift"):
                impl._replay_verified_body([], {}, {}, {}, {}, {}, manifest)

    def test_body_drift_precedes_analysis(self):
        manifest = load("literary-body")
        revisions = [load(f"part{part}.revision") for part in range(1, 5)]
        dependency = load("part2-part2.revision")
        with tempfile.TemporaryDirectory() as directory:
            sidecar = Path(directory) / "scope.json"
            with patch.object(diagnostic, "_replay_verified_body", return_value=(
                    {"verified": True, "source_text_included": False}, "synthetic"
            )), patch.object(diagnostic, "analyze_deterministic_metrics") as analyze:
                with self.assertRaisesRegex(ValueError, "body identity drift"):
                    diagnostic.build_diagnostic(revisions, dependency, {}, {}, {}, {}, manifest,
                                                scope_output=sidecar,
                                                scope_comparison_output=Path(directory) / "comparison.json")
                analyze.assert_not_called()
                self.assertFalse(sidecar.exists())
                self.assertFalse((Path(directory) / "comparison.json").exists())

    def test_create_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "diagnostic.json"
            diagnostic.write_new(path, {"source_text_included": False})
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                diagnostic.write_new(path, {"source_text_included": True})
            self.assertEqual(path.read_bytes(), original)

    def test_dash_positions_are_disjoint_and_source_free(self):
        text = "  — alpha-beta\r\n– line\n\n  ‐ alpha‑beta 5‒6 PRIVATE—word!—! - "
        result = diagnostic.dash_position_counts(text)
        self.assertEqual(result["counted_by_position"], {
            "paragraph_leading": 2, "between_alnum": 3,
            "whitespace_adjacent": 2, "other": 1,
        })
        self.assertEqual(result["counted_dash_total"], 8)
        self.assertEqual(result["excluded_token_internal_ascii_hyphens"], 1)
        self.assertEqual(result["counted_by_glyph_and_position"]["U+2014"], {
            "paragraph_leading": 1, "between_alnum": 1,
            "whitespace_adjacent": 0, "other": 1,
        })
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual(diagnostic.dash_position_counts("")["counted_dash_total"], 0)

    def test_dash_inventory_refuses_unbound_body_and_count_drift(self):
        from hashlib import sha256
        body = "— test."
        analysis = analyze_deterministic_metrics(body)
        with self.assertRaisesRegex(ValueError, "identity drift"):
            diagnostic.build_dash_inventory(body, analysis)
        with patch.object(diagnostic, "BODY_SHA256", sha256(body.encode()).hexdigest()):
            with self.assertRaisesRegex(ValueError, "count drift"):
                diagnostic.build_dash_inventory(body, analysis)
        with patch("scriptorium.metrics.punctuation_counts", return_value={"dash": 999}):
            with self.assertRaisesRegex(ValueError, "reconciliation failed"):
                diagnostic.dash_position_counts(body)
