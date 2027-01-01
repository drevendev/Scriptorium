import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scriptorium.dersu_modern_revisions import capture, expected_pages, OBSERVED_REVISIONS, main


def fixture(pages):
    return {
        p["title"]: {
            "page_id": p["ordinal"] + 100,
            "revision_id": OBSERVED_REVISIONS.get(p["ordinal"], p["ordinal"] + 200),
            "revision_timestamp": "2026-11-24T17:11:00Z",
            "mediawiki_sha1": "a" * 40,
        }
        for p in reversed(pages)
    }


class DersuModernInventoryTests(unittest.TestCase):
    def test_exact_order_and_scope(self):
        result = capture(fetcher=fixture)
        chapters = result["chapters"]
        self.assertEqual([r["ordinal"] for r in chapters], list(range(1, 31)))
        self.assertEqual(len({r["title"] for r in chapters}), 30)
        self.assertTrue(chapters[0]["title"].endswith("/I. ОТЪЕЗД"))
        self.assertTrue(chapters[29]["title"].endswith("/XXX. СМЕРТЬ ДЕРСУ"))
        self.assertEqual([chapters[i - 1]["revision_id"] for i in (1, 15, 30)],
                         [5835352, 5774038, 5808131])
        self.assertEqual(result["index"]["revision_id"], 5823638)
        self.assertEqual(result["revision_selection"], "API_CURRENT_NOT_FLAGGED_STABLE")
        self.assertEqual(result["prefaces_and_appendices"], "EXCLUDED_FROM_CHAPTER_INVENTORY")
        self.assertEqual(result["first_edition_equivalence"], "NOT_VERIFIED")
        self.assertEqual(result["editorial_rights"], "UNVERIFIED")
        self.assertEqual(result["size_threshold"], "NOT_RUN")
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertEqual(result["fantlab_input_identity"], "UNKNOWN")
        self.assertFalse(result["corpus_admitted"])
        self.assertEqual(result, capture(fetcher=lambda p: dict(reversed(list(fixture(p).items())))))

    def test_refusals(self):
        pages = expected_pages()
        for case in ("missing", "extra", "duplicate_page", "duplicate_revision",
                     "index_drift", "chapter_drift", "stable_instead_of_current",
                     "invalid_digest", "invalid_date", "prose", "bool", "invalid_record"):
            with self.subTest(case=case):
                observed = fixture(pages)
                first, second = observed[pages[1]["title"]], observed[pages[2]["title"]]
                if case == "missing":
                    observed.pop(pages[30]["title"])
                elif case == "extra":
                    observed["unexpected"] = first.copy()
                elif case == "duplicate_page":
                    second["page_id"] = first["page_id"]
                elif case == "duplicate_revision":
                    second["revision_id"] = first["revision_id"]
                elif case == "index_drift":
                    observed[pages[0]["title"]]["revision_id"] += 1
                elif case == "chapter_drift":
                    observed[pages[15]["title"]]["revision_id"] += 1
                elif case == "stable_instead_of_current":
                    first["revision_id"] = 1598540
                elif case == "invalid_digest":
                    first["mediawiki_sha1"] = "z" * 40
                elif case == "invalid_date":
                    first["revision_timestamp"] = "2026-02-30T00:00:00Z"
                elif case == "prose":
                    first["content"] = "synthetic private text"
                elif case == "bool":
                    first["page_id"] = True
                else:
                    observed[pages[2]["title"]] = None
                with self.assertRaises(ValueError):
                    capture(fetcher=lambda _: observed)

    def test_create_only_deterministic_receipt(self):
        result = capture(fetcher=fixture)
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.json"
            second = Path(directory) / "second.json"
            with patch("scriptorium.dersu_modern_revisions.capture", return_value=result):
                self.assertEqual(main(["--output", str(first)]), 0)
                self.assertEqual(main(["--output", str(second)]), 0)
                before = first.read_bytes()
                self.assertEqual(before, second.read_bytes())
                self.assertEqual(json.loads(before), result)
                with self.assertRaises(FileExistsError):
                    main(["--output", str(first)])
                self.assertEqual(first.read_bytes(), before)
