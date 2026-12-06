import json
import unittest
from hashlib import sha256
from scriptorium.pallada_djvu_retrospective import PAGES, diagnose, normalize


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


if __name__ == "__main__":
    unittest.main()
