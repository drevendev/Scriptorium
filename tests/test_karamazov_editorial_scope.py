"""Synthetic controls for exact editorial-scope replay and source-free receipts."""
from copy import deepcopy
from hashlib import sha1
import json
import unittest
from unittest.mock import patch

from scriptorium import karamazov_editorial_scope as audit
from scriptorium import karamazov_freeze as freeze
from scriptorium import karamazov_diagnostic as diagnostic
from test_karamazov_diagnostic import synthetic_sources


def page(body, outside=""):
    return "{{Отексте|АВТОР=Автор}}\n<onlyinclude>" + body + "</onlyinclude>\n" + outside


class KaramazovEditorialScopeTests(unittest.TestCase):
    def test_retention_and_exclusions_are_not_raw_counts(self):
        raw = page(
            "Начало {{Опечатка|старое|новое|О2}} и {{NB}} конец. "
            "{{Примечание ВТ|{{Опечатка|а|б|О1}}}}"
            "<noinclude>{{NB}}</noinclude>",
            "{{Опечатка|вне|текста|О3}}",
        )
        inventory = audit.segment_inventory(raw, "book_chapter")
        self.assertEqual(inventory["raw_candidate_starts"], 5)
        self.assertEqual(inventory["after_noinclude_starts"], 4)
        self.assertEqual(inventory["after_editor_notes_starts"], 3)
        self.assertEqual(inventory["scope"], "EXACT_BODY_RESTORED")
        self.assertEqual(inventory["events"], [
            {"kind": "TYPO", "correction_class": "О2",
             "original_argument_chars": 6, "corrected_argument_chars": 5,
             "arguments_equal": False, "retained_in_body": True},
            {"kind": "NB", "retained_in_body": True},
            {"kind": "TYPO", "correction_class": "О3",
             "original_argument_chars": 3, "corrected_argument_chars": 6,
             "arguments_equal": False, "retained_in_body": False},
        ])
        self.assertNotIn("новое", json.dumps(inventory, ensure_ascii=False))

    def test_same_arguments_and_inline_rendering(self):
        result = audit.segment_inventory(
            page("Тест {{Опечатка|слово|слово|О1}} и {{Опечатка|а|''б''|О3}}."),
            "book_chapter",
        )
        self.assertTrue(result["events"][0]["arguments_equal"])
        self.assertTrue(all(e["retained_in_body"] for e in result["events"]))

    def test_unrecognized_shapes_and_collision_refuse(self):
        for body in ("{{NB|x}}", "{{Опечатка|a|b|unknown}}",
                     "SCRIPTORIUMEDITORIALPROBE {{NB}}",
                     "{{Опечатка|a|{{NB}}|О1}}"):
            with self.subTest(body=body):
                with self.assertRaises(ValueError):
                    audit.segment_inventory(page("Начало " + body + " конец"), "book_chapter")

    def test_restoration_is_required_even_when_marker_found(self):
        original = freeze.extract_karamazov_body

        def changed(raw, *, kind):
            body = original(raw, kind=kind)
            if audit._MARKER_PREFIX in body:
                return body + " unexpected"
            return body

        with patch.object(freeze, "extract_karamazov_body", side_effect=changed):
            with self.assertRaisesRegex(audit.AuditRefusal, "BODY_RESTORATION_MISMATCH"):
                audit.segment_inventory(page("Начало {{NB}} конец"), "book_chapter")

    @classmethod
    def setUpClass(cls):
        records = synthetic_sources()
        title = freeze.expected_segments()[2]["title"]
        records[title]["wikitext"] = page(
            "Секретная строка {{Опечатка|ошибка|правка|О1}} {{NB}} конец. "
            + "Слово повести. " * 700
        )
        for record in records.values():
            record["mediawiki_sha1"] = sha1(record["wikitext"].encode("utf-8")).hexdigest()
        cls.manifest = freeze.build_manifest(fetcher=lambda _: records)
        cls.sources = {key: record["wikitext"] for key, record in records.items()}

    def replay(self, sources=None, manifest=None):
        body = self.manifest["composite_identity"]
        with patch.object(diagnostic, "FROZEN_BODY_CHARACTERS", body["character_count_including_spaces"]), \
                patch.object(diagnostic, "FROZEN_BODY_SHA256", body["raw_sha256"]):
            return audit.build_receipt(
                self.manifest if manifest is None else manifest,
                fetcher=lambda _: self.sources if sources is None else sources,
            )

    def test_complete_replay_source_free(self):
        receipt = self.replay()
        self.assertEqual(receipt["raw_sha1_verified_segments"], 98)
        self.assertEqual(receipt["retained_typo_count"], 1)
        self.assertEqual(receipt["retained_nb_count"], 1)
        self.assertEqual(receipt["segments"][0]["scope"], "INDEX_FRONT_MATTER_NOT_TEMPLATE_EXPANDED")
        self.assertEqual(receipt["baseline_body_identity"], self.manifest["composite_identity"])
        self.assertFalse(receipt["source_text_included"])
        self.assertFalse(receipt["public_tag_rights_cleared"])
        self.assertFalse(receipt["m2_parity_admissible"])
        self.assertEqual(receipt["metric_impact"], "NOT_RUN")
        payload = json.dumps(receipt, ensure_ascii=False)
        for text in ("Секретная строка", "ошибка", "правка", "Слово повести"):
            self.assertNotIn(text, payload)

    def test_single_event_counterfactual_preserves_other_events_and_scope(self):
        raw = page("Начало {{Опечатка|старое|новое|О1}} и {{NB}} конец.",
                   "{{Опечатка|вне|текста|О3}}")
        variants = []
        inventory = audit.segment_inventory(raw, "book_chapter", _variants=variants)
        baseline = freeze.extract_karamazov_body(raw, kind="book_chapter")
        self.assertEqual(variants, [
            (0, baseline.replace("новое", "старое", 1)),
            (1, baseline.replace("NB", "", 1)),
        ])
        self.assertFalse(inventory["events"][2]["retained_in_body"])
        self.assertNotIn("старое", json.dumps(inventory, ensure_ascii=False))

    def test_sensitivity_full_replay_has_independent_numeric_deltas(self):
        body = self.manifest["composite_identity"]
        with patch.object(diagnostic, "FROZEN_BODY_CHARACTERS", body["character_count_including_spaces"]), \
                patch.object(diagnostic, "FROZEN_BODY_SHA256", body["raw_sha256"]):
            result = audit.build_sensitivity(self.manifest, fetcher=lambda _: self.sources)
        self.assertEqual(result["raw_sha1_verified_segments"], 98)
        self.assertEqual([case["kind"] for case in result["cases"]], ["TYPO", "NB"])
        for case in result["cases"]:
            self.assertEqual(len(case["metrics"]), 29)
            for row in case["metrics"]:
                a, b = row["baseline"], row["counterfactual"]
                self.assertEqual(row["delta"], None if a is None or b is None else b - a)
        chars = "fantlab.general.characters"
        self.assertEqual(next(row["delta"] for row in result["cases"][1]["metrics"]
                              if row["metric_id"] == chars), -2)
        self.assertFalse(result["public_tag_rights_cleared"])
        self.assertFalse(result["m2_parity_admissible"])
        payload = json.dumps(result, ensure_ascii=False)
        for text in ("Секретная строка", "ошибка", "правка", "Слово повести"):
            self.assertNotIn(text, payload)

    def test_raw_drift_even_if_frozen_body_unchanged(self):
        sources = dict(self.sources)
        title = freeze.expected_segments()[2]["title"]
        sources[title] += "\n<noinclude>outside body</noinclude>"
        with self.assertRaisesRegex(audit.AuditRefusal, "RAW_SHA1_MISMATCH ordinal=3"):
            self.replay(sources=sources)

    def test_body_drift_even_with_new_raw_hash(self):
        sources = dict(self.sources)
        title = freeze.expected_segments()[2]["title"]
        sources[title] = sources[title].replace("Секретная строка", "Другая строка", 1)
        manifest = deepcopy(self.manifest)
        encoding = manifest["source_identity_encoding"]
        hashes = encoding["mediawiki_sha1_hex_concat"]
        encoding["mediawiki_sha1_hex_concat"] = (
            hashes[:80] + sha1(sources[title].encode("utf-8")).hexdigest() + hashes[120:]
        )
        with self.assertRaisesRegex(ValueError, "frozen composite identity drift"):
            self.replay(sources=sources, manifest=manifest)


if __name__ == "__main__":
    unittest.main()
