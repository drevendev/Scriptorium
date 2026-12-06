import json
import unittest
from hashlib import sha256
from scriptorium.pallada_djvu_retrospective import (
    PAGES, diagnose, normalize, diagnose_title_distance, edit_distance,
)


def fixture_anchor(key, page, words):
    tokens = words.split()
    return (key, page, len(tokens), sha256(words.encode()).hexdigest(),
            sha256(" ".join(map(normalize, tokens)).encode()).hexdigest(), "synthetic")


ANCHORS = tuple(fixture_anchor(*row) for row in (
    ("journey_end", 534, "путь окончен"),
    ("retrospective_title", 535, "новая глава"),
    ("retrospective_start", 535, "начало рассказа"),
    ("retrospective_end", 573, "конец рассказа"),
))


def fixture_pages():
    pages = dict.fromkeys(PAGES, b"")
    pages[10] = "новая глава 522".encode()
    pages[534] = "путь оконченъ".encode()
    pages[535] = "Новая глава\nНачало рассказа".encode()
    pages[573] = "конецъ рассказа".encode()
    return pages


class RetrospectiveProbeTests(unittest.TestCase):
    def test_normalized_matches_and_title_control(self):
        receipt = diagnose(fixture_pages(), anchors=ANCHORS)
        self.assertEqual(receipt["status"], "LOCAL_ANCHORS_MATCH")
        self.assertEqual([x["physical_page"] for x in receipt["anchors"][1]["normalized_hits"]], [10, 535])
        self.assertEqual(receipt["anchors"][0]["literal_hits"], [])
        self.assertTrue(receipt["title_before_opening"])
        self.assertEqual(receipt["body_selection"], "NOT_RUN")
        self.assertFalse(receipt["admitted_for_calibration"])

    def test_wrong_page_and_duplicate_narrative(self):
        for duplicate in (False, True):
            pages = fixture_pages()
            pages[536] = pages[534]
            if not duplicate:
                pages[534] = b""
            result = diagnose(pages, anchors=ANCHORS)
            self.assertEqual(result["status"], "UNRESOLVED")
            self.assertEqual(result["anchors"][0]["status"], "WRONG_PAGE_OR_AMBIGUOUS")

    def test_title_order_and_line_start(self):
        for value in ("Начало рассказа\nНовая глава", "Предисловие Новая глава\nНачало рассказа",
                      "Новая глава\nНовая глава\nНачало рассказа"):
            pages = fixture_pages()
            pages[535] = value.encode()
            result = diagnose(pages, anchors=ANCHORS)
            self.assertFalse(result["title_before_opening"])
            self.assertEqual(result["status"], "UNRESOLVED")

    def test_normalization_is_narrow(self):
        self.assertEqual(normalize("Лѣтъ,"), "лет,")
        self.assertEqual(normalize("Іюнь"), "июнь")
        self.assertEqual(normalize("Съездъ"), "съезд")
        self.assertEqual(normalize("Ёжъ."), "ёж.")
        self.assertNotEqual(normalize("ёж"), normalize("еж"))

    def test_refusals(self):
        pages = fixture_pages()
        del pages[536]
        with self.assertRaises(ValueError):
            diagnose(pages, anchors=ANCHORS)
        pages = fixture_pages()
        pages[536] = b"\xff"
        with self.assertRaises(UnicodeError):
            diagnose(pages, anchors=ANCHORS)

    def test_no_prose_and_deterministic(self):
        pages = fixture_pages()
        pages[575] = b"PRIVATE_SENTINEL"
        result = diagnose(pages, anchors=ANCHORS)
        self.assertEqual(result, diagnose(pages, anchors=ANCHORS))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))
        self.assertFalse(result["source_text_included"])
        self.assertFalse(result["m2_parity_admissible"])
        self.assertEqual(result["print_collation"], "NOT_RUN")



class TitleDistanceTests(unittest.TestCase):
    def pages(self, **kwargs):
        pages = dict.fromkeys(PAGES, b"")
        for page, value in kwargs.items():
            pages[int(page[1:])] = value.encode()
        return pages

    def row(self, result, page):
        return next(row for row in result["pages"] if row["physical_page"] == page)

    def test_exact_and_historical_title(self):
        result = diagnose_title_distance(self.pages(p10="Черезъ двадцать лѣтъ", p535="Через двадцать лет"))
        for page in (10, 535):
            row = self.row(result, page)
            self.assertEqual(row["counts_by_distance"][0], 1)
            self.assertEqual(row["minimum_distance_within_limit"], 0)
        self.assertEqual(result["body_selection"], "NOT_RUN")

    def test_split_and_glyph(self):
        result = diagnose_title_distance(self.pages(p535="Через двад цать лет", p534="Через двадцать лст"))
        self.assertEqual(self.row(result, 535)["minimum_distance_within_limit"], 1)
        self.assertTrue(any(x["same_nonspace"] for x in self.row(result, 535)["offsets"]))
        self.assertEqual(self.row(result, 534)["minimum_distance_within_limit"], 1)
        self.assertFalse(any(x["same_nonspace"] for x in self.row(result, 534)["offsets"]))

    def test_missing_and_truncation(self):
        result = diagnose_title_distance(self.pages(p535="\n".join(["Через двадцать лет"] * 40)))
        row = self.row(result, 535)
        self.assertEqual(row["counts_by_distance"][0], 40)
        self.assertEqual(len(row["offsets"]), 32)
        self.assertTrue(row["offsets_truncated"])
        self.assertIsNone(self.row(result, 534)["minimum_distance_within_limit"])

    def test_no_prose_and_refusals(self):
        pages = self.pages(p535="PRIVATE_SENTINEL Через двадцать лст")
        result = diagnose_title_distance(pages)
        self.assertEqual(result, diagnose_title_distance(pages))
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))
        pages[535] = b"\xff"
        with self.assertRaises(UnicodeError):
            diagnose_title_distance(pages)
        del pages[535]
        with self.assertRaises(ValueError):
            diagnose_title_distance(pages)

    def test_distance(self):
        self.assertEqual(edit_distance("", "abc"), 3)
        self.assertEqual(edit_distance("abc", ""), 3)
        self.assertEqual(edit_distance("abc", "abc"), 0)
        self.assertEqual(edit_distance("abc", "axc"), 1)
        self.assertEqual(edit_distance("abc", "ac"), 1)
        self.assertEqual(edit_distance("ac", "abc"), 1)


if __name__ == "__main__":
    unittest.main()
