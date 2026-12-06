import unittest
from scriptorium.sakhalin_revisions import capture, expected_pages, OBSERVED_REVISIONS


def fixture(pages):
    return {p["title"]: {"page_id": p["ordinal"] + 100, "revision_id": OBSERVED_REVISIONS.get(p["ordinal"], p["ordinal"] + 200), "revision_timestamp": "2026-01-04T08:00:00Z", "mediawiki_sha1": "a" * 40} for p in reversed(pages)}


class SakhalinInventoryTests(unittest.TestCase):
    def test_exact_order(self):
        result = capture(fetcher=fixture)
        self.assertEqual([r["ordinal"] for r in result["chapters"]], list(range(1, 24)))
        self.assertEqual(result["chapters"][21]["revision_id"], 5800027)
        self.assertEqual(result["index"]["revision_id"], 5680798)
        self.assertFalse(result["corpus_admitted"])
        self.assertEqual(result["literary_body"], "NOT_RUN")

    def test_refusals(self):
        pages = expected_pages()
        for case in ("missing", "extra", "duplicate_page", "duplicate_revision", "drift", "invalid_digest", "invalid_date", "prose", "bool"):
            with self.subTest(case=case):
                observed = fixture(pages)
                first, second = observed[pages[1]["title"]], observed[pages[2]["title"]]
                if case == "missing":
                    observed.pop(pages[22]["title"])
                elif case == "extra":
                    observed["unexpected"] = first.copy()
                elif case == "duplicate_page":
                    second["page_id"] = first["page_id"]
                elif case == "duplicate_revision":
                    second["revision_id"] = first["revision_id"]
                elif case == "drift":
                    observed[pages[22]["title"]]["revision_id"] += 1
                elif case == "invalid_digest":
                    first["mediawiki_sha1"] = "z" * 40
                elif case == "invalid_date":
                    first["revision_timestamp"] = "2026-02-30T00:00:00Z"
                elif case == "prose":
                    first["content"] = "synthetic private text"
                else:
                    first["page_id"] = True
                with self.assertRaises(ValueError):
                    capture(fetcher=lambda _: observed)
