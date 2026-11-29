import copy
from hashlib import sha256
import json
import unittest

from scriptorium import hyperboloid_editorial_scope as scope
from scriptorium import hyperboloid_freeze as freeze
from test_hyperboloid_freeze import _revision_manifest, _source_shape


class HyperboloidEditorialScopeTests(unittest.TestCase):
    def fixture(self):
        raw = _source_shape("PRIVATE_SYNTHETIC_BODY " + "а" * 300_001)
        for index in range(132, 0, -1):
            label = str(index - 1) if index > 1 else "PRIVATE_TITLE"
            raw = raw.replace(f"=== {index} ===", f"=== {label} ===", 1)
        # The original fixture labels 0..8; replace without chaining.
        for index in range(8, -1, -1):
            closing = "}" if index == 8 else "]"
            raw = raw.replace(f"<sup><u>[{index}]</u></sup>",
                              f"<sup><u>[{index+1}{closing}</u></sup>", 1)
        raw = raw.replace("<sup><u>[1]</u></sup>",
                          "[https://example.invalid/PRIVATE_URL <sup><u>[1]</u></sup>]", 1)
        rev = _revision_manifest()
        encoded = raw.encode("utf-8")
        rev["source_identity"].update(
            wikitext_character_count=len(raw), wikitext_utf8_byte_count=len(encoded),
            wikitext_sha256=sha256(encoded).hexdigest(),
        )
        fetcher = lambda **_: {**rev["source_identity"], "wikitext": raw}
        body = freeze.build_body_manifest(rev, fetcher=fetcher)
        return raw, rev, body, fetcher

    def test_bound_inventory_and_privacy(self):
        raw, rev, body, fetcher = self.fixture()
        receipt = scope.build_receipt(rev, body, fetcher=fetcher)
        inventory = receipt["inventory"]
        self.assertEqual(inventory["heading_count"], 132)
        self.assertEqual(inventory["numeric_heading_count"], 131)
        self.assertTrue(inventory["after_first_heading_exact_1_to_131"])
        self.assertEqual(inventory["marker_count"], 9)
        self.assertEqual(inventory["marker_shapes"],
                         {"bracketed_digit": 8, "mixed_closer_digit": 1})
        self.assertTrue(inventory["marker_labels_exact_1_to_9"])
        self.assertEqual(inventory["marker_inner_character_count"], 27)
        self.assertEqual(inventory["explicit_external_link_wrapper_count"], 1)
        self.assertEqual(inventory["markers_by_preceding_heading_ordinal"], [(132, 9)])
        self.assertTrue(receipt["baseline_body_replayed"])
        self.assertFalse(receipt["public_tag_rights_cleared"])
        self.assertEqual(receipt["metric_impact"], "NOT_RUN")
        self.assertNotIn("PRIVATE_", json.dumps(receipt))

    def test_refuses_raw_and_body_drift(self):
        raw, rev, body, fetcher = self.fixture()
        with self.assertRaisesRegex(ValueError, "byte identity mismatch"):
            scope.build_receipt(rev, body, fetcher=lambda **_: {
                **rev["source_identity"], "wikitext": raw.replace("PRIVATE_TITLE", "OTHER__TITLE")
            })
        altered = copy.deepcopy(body)
        altered["literary_body_identity"]["raw_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "frozen body replay mismatch"):
            scope.build_receipt(rev, altered, fetcher=fetcher)

    def test_unknown_marker_and_heading_not_promoted(self):
        raw, *_ = self.fixture()
        inventory = scope.scope_inventory(raw.replace("[9}", "PRIVATE_MARKER", 1)
                                            .replace("=== 131 ===", "=== 130 ===", 1))
        self.assertEqual(inventory["marker_shapes"]["unclassified"], 1)
        self.assertFalse(inventory["marker_labels_exact_1_to_9"])
        self.assertFalse(inventory["after_first_heading_exact_1_to_131"])
        self.assertNotIn("PRIVATE_", json.dumps(inventory))


if __name__ == "__main__":
    unittest.main()
