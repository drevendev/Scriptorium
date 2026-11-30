import json
import re
import unittest

from scriptorium import hyperboloid_marker_impact as impact
from scriptorium import hyperboloid_freeze as freeze
from scriptorium.metrics import analyze_deterministic_metrics
from test_hyperboloid_freeze import _source_shape


def linked_fixture():
    raw = _source_shape("PRIVATE_NARRATIVE [1]. Обычный текст.")
    return re.sub(r"<sup><u>\[([0-8])\]</u></sup>",
                  lambda m: f"[https://example.invalid/PRIVATE_URL <sup><u>[{int(m.group(1))+1}]</u></sup>]",
                  raw)


class MarkerImpactTests(unittest.TestCase):
    def test_only_source_bound_markers_removed(self):
        raw = linked_fixture()
        before, after = impact.project_without_markers(raw)
        self.assertEqual(before, freeze.extract_literary_body(raw))
        self.assertIn("PRIVATE_NARRATIVE [1].", after)
        self.assertEqual(before.count("[1]"), 2)
        self.assertEqual(after.count("[1]"), 1)
        for ordinal in range(2, 10):
            self.assertNotIn(f"[{ordinal}]", after)
        self.assertLess(len(after), len(before))
        rows = impact.compare_metrics(analyze_deterministic_metrics(before),
                                      analyze_deterministic_metrics(after))
        self.assertEqual(len(rows), 29)
        by_id = {row["metric_id"]: row for row in rows}
        self.assertEqual(by_id["fantlab.general.characters"]["delta"], len(after)-len(before))
        self.assertIsNone(by_id["fantlab.vocabulary.active_dictionary"]["delta"])
        self.assertNotIn("PRIVATE_", json.dumps(rows))

    def test_refuses_unwrapped_wrong_or_reordered_markers(self):
        raw = linked_fixture()
        for altered in (
            raw.replace("[https://example.invalid/PRIVATE_URL <sup><u>[1]</u></sup>]",
                        "<sup><u>[1]</u></sup>", 1),
            raw.replace("<u>[1]</u>", "<u>[1}</u>", 1),
            raw.replace("<u>[2]</u>", "<u>[1]</u>", 1),
            raw.replace("PRIVATE_NARRATIVE", "SCRIPTORIUMMARKERSENTINEL1END", 1),
        ):
            with self.subTest():
                with self.assertRaises(ValueError):
                    impact.project_without_markers(altered)

    def test_refuses_lexical_join(self):
        raw = linked_fixture().replace(
            "[https://example.invalid/PRIVATE_URL <sup><u>[1]</u></sup>]",
            "слово[https://example.invalid/PRIVATE_URL <sup><u>[1]</u></sup>]слово", 1)
        with self.assertRaisesRegex(ValueError, "join lexical"):
            impact.project_without_markers(raw)


if __name__ == "__main__":
    unittest.main()
