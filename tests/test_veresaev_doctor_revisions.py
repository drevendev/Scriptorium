import unittest
from scriptorium.veresaev_doctor_revisions import capture, expected_pages, OBSERVED_REVISIONS, EDITION


def fixture(pages):
    return {p["title"]: {"page_id": p["ordinal"] + 100,
                        "revision_id": OBSERVED_REVISIONS.get(p["ordinal"], p["ordinal"] + 200),
                        "revision_timestamp": "2026-01-04T08:00:00Z",
                        "mediawiki_sha1": "a" * 40} for p in reversed(pages)}


class VeresaevInventoryTests(unittest.TestCase):
    def test_exact_order_and_scope(self):
        pages = expected_pages()
        self.assertEqual(len(pages), 25)
        self.assertEqual(len({p["title"] for p in pages}), 25)
        result = capture(fetcher=fixture)
        self.assertEqual([r["ordinal"] for r in result["chapters"]], list(range(1, 23)))
        self.assertEqual([r["title"] for r in result["chapters"]],
                         [f"{EDITION}/{i:02d}" for i in range(1, 23)])
        self.assertEqual(result["edition_list"]["revision_id"], 5760812)
        self.assertEqual(result["scan_index"]["revision_id"], 5761523)
        self.assertEqual(result["preface"]["revision_id"], 5760674)
        self.assertEqual(result["chapters"][0]["revision_id"], 5760665)
        self.assertEqual(result["chapters"][-1]["revision_id"], 5760795)
        self.assertEqual(result["print_end_boundary"], "UNVERIFIED_CONFLICT_343_345")
        self.assertEqual(result["character_threshold"], "NOT_RUN")
        self.assertEqual(result["preface_inclusion"], "UNDECIDED")
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertFalse(result["corpus_admitted"])
        self.assertFalse(result["source_text_included"])

    def test_refusals(self):
        pages = expected_pages()
        for case in ("missing", "extra", "duplicate_page", "duplicate_revision",
                     "invalid_digest", "invalid_date", "prose", "bool", "foreign_edition"):
            with self.subTest(case=case):
                observed = fixture(pages)
                first, second = observed[pages[3]["title"]], observed[pages[4]["title"]]
                if case == "missing":
                    observed.pop(pages[4]["title"])
                elif case == "extra":
                    observed["unexpected"] = first.copy()
                elif case == "duplicate_page":
                    second["page_id"] = first["page_id"]
                elif case == "duplicate_revision":
                    second["revision_id"] = first["revision_id"]
                elif case == "invalid_digest":
                    first["mediawiki_sha1"] = "z" * 40
                elif case == "invalid_date":
                    first["revision_timestamp"] = "2026-02-30T00:00:00Z"
                elif case == "prose":
                    first["content"] = "synthetic private text"
                elif case == "foreign_edition":
                    observed[pages[3]["title"].replace("ВТ:Ё", "ДО")] = observed.pop(pages[3]["title"])
                else:
                    first["page_id"] = True
                with self.assertRaises(ValueError):
                    capture(fetcher=lambda _: observed)

    def test_every_observed_revision_refuses_drift(self):
        for page in expected_pages():
            if page["ordinal"] not in OBSERVED_REVISIONS:
                continue
            with self.subTest(ordinal=page["ordinal"]):
                observed = fixture(expected_pages())
                observed[page["title"]]["revision_id"] += 1
                with self.assertRaisesRegex(ValueError, "observed revision drift"):
                    capture(fetcher=lambda _: observed)
