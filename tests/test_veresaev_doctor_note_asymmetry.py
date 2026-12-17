"""Synthetic controls for the pinned, asymmetric editor-note audit."""
import json
import unittest
from hashlib import sha1
from unittest.mock import patch

from scriptorium import veresaev_doctor_note_asymmetry as audit


def fixture():
    refs = "<ref>Private alpha</ref><ref>Private beta</ref><ref>Private gamma</ref>"
    old = "{{ы|1—2 ст}}{{примечание ВТ|Private gloss}}. " + refs
    new = "{{ы|1—2 см}} " + refs
    return "<noinclude>header</noinclude>{{ВАР|" + old + "<!-- -->|<!-- -->" + new + "}}<noinclude>footer</noinclude>"


class NoteAsymmetryTests(unittest.TestCase):
    def test_literal_and_receipt(self):
        raw = fixture()
        with patch.dict(audit.PIN, {"mediawiki_sha1": sha1(raw.encode()).hexdigest()}):
            result = audit.capture(lambda rows: {rows[0]["title"]: raw})
        self.assertEqual(result["editor_note_calls"], [1, 0])
        self.assertEqual(result["ordinary_ref_counts"], [3, 3])
        self.assertTrue(result["numeric_range_equal"])
        self.assertFalse(result["corpus_admitted"])
        self.assertNotIn("Private", json.dumps(result))

    def test_refusals(self):
        raw = fixture()
        cases = [
            raw.replace("{{примечание ВТ|Private gloss}}", ""),
            raw.replace("{{ы|1—2 см}}", "{{ы|1—2 см}}{{примечание ВТ|Private extra}}"),
            raw.replace("{{ы|1—2 см}}", "{{ы|1—3 см}}"),
            raw.replace("{{ы|1—2 см}}", "{{ы|1—2 ст}}"),
            raw.replace("{{ы|1—2 ст}}{{примечание", "{{ы|1—2 ст}} {{примечание"),
            raw.replace("{{ы|1—2 см}}", "{{ы|1—2 см}}."),
            raw.replace("<ref>Private alpha</ref>", "", 1),
            raw.replace("<ref>Private alpha", '<ref name="s8">Private alpha', 1),
            raw.replace("{{ы|1—2 ст}}", "{{wrap|{{ы|1—2 ст}}}}"),
            raw.replace("Private gloss", " "),
        ]
        for n, value in enumerate(cases):
            with self.subTest(case=n), self.assertRaises(ValueError):
                audit.classify(value)
        with self.assertRaisesRegex(ValueError, "REPLAY_DIGEST"):
            audit.capture(lambda rows: {rows[0]["title"]: raw})
        with self.assertRaisesRegex(ValueError, "REPLAY_INVENTORY"):
            audit.capture(lambda rows: {})
