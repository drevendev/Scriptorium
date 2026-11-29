import json
import re
import unittest

from scriptorium import hyperboloid_freeze as freeze
from scriptorium import hyperboloid_frontmatter_impact as front
from scriptorium import hyperboloid_marker_impact as impact
from scriptorium.metrics import analyze_deterministic_metrics
from test_hyperboloid_freeze import _source_shape


def fixture():
    def heading(match):
        n = int(match.group(1))
        return "=== " + (front._TITLE if n == 1 else "* * *" if n == 132 else str(n-1)) + " ==="
    raw = re.sub(r"=== (\d+) ===", heading, _source_shape(""))
    return raw.replace("Абзац 1.", "PRIVATE_NOTE. Авторская помета.", 1).replace(
        "Абзац 2.", "PRIVATE_NARRATIVE. " + front._TITLE + ". [1]", 1)


class FrontmatterImpactTests(unittest.TestCase):
    def test_exact_suffix_and_structure(self):
        raw = fixture()
        before, after, structure = front.project_without_frontmatter(raw)
        self.assertEqual(before, freeze.extract_literary_body(raw))
        self.assertTrue(after.startswith("1\n\n"))
        self.assertNotIn("PRIVATE_NOTE", after)
        self.assertIn("PRIVATE_NARRATIVE", after)
        self.assertIn(front._TITLE, after)
        self.assertIn("* * *", after)
        self.assertIn("[1]", after)
        self.assertEqual(structure["numbered_chapters"], 130)
        self.assertEqual(len(before)-len(after),
                         structure["removed_rendered_prefix_character_count"]+2)
        self.assertTrue(structure["complete_suffix_byte_identity_verified"])
        rows = impact.compare_metrics(analyze_deterministic_metrics(before),
                                      analyze_deterministic_metrics(after))
        self.assertEqual(len(rows), 29)
        self.assertNotIn("PRIVATE_", json.dumps([structure, rows]))

    def test_refuses_wrong_heading_shape(self):
        raw = fixture()
        for altered in (
            raw.replace(front._TITLE, "Unexpected title", 1),
            raw.replace("=== 2 ===", "=== 1 ===", 1),
            raw.replace("=== * * * ===", "=== 131 ===", 1),
            raw.replace("PRIVATE_NOTE. Авторская помета.", "", 1),
        ):
            with self.subTest():
                with self.assertRaises(ValueError):
                    front.project_without_frontmatter(altered)

    def test_refuses_unexpected_text_before_title(self):
        raw = fixture().replace("=== " + front._TITLE, "Unexpected prefix.\n\n=== " + front._TITLE, 1)
        with self.assertRaises(ValueError):
            front.project_without_frontmatter(raw)


if __name__ == "__main__":
    unittest.main()
