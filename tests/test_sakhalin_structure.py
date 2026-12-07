import copy
import json
import unittest
from unittest.mock import patch

from scriptorium.sakhalin_structure import inspect_chapter, inventory

ROW = {"ordinal": 22, "page_id": 101571, "revision_id": 5800027,
       "title": "Остров Сахалин (Чехов)/Глава 22"}


def payload():
    return {"parse": {"title": ROW["title"], "pageid": ROW["page_id"],
                      "revid": ROW["revision_id"], "showtoc": False,
                      "tocdata": {"sections": [
                          {"line": "Примечания", "fromTitle": ROW["title"].replace(" ", "_"), "hLevel": 2},
                          {"line": "<i>Примечания</i>", "fromTitle": "Template:PRIVATE_SENTINEL"},
                          {"line": "PRIVATE_SENTINEL"}]},
                      "templates": [{"ns": 10, "title": "Template:PRIVATE_SENTINEL"},
                                    {"ns": 828, "title": "Module:PRIVATE_SENTINEL"}]}}


class SakhalinStructureTests(unittest.TestCase):
    def test_fixed_labels_and_counts_only(self):
        result = inspect_chapter(ROW, payload())
        self.assertEqual(result["reported_headings"], [
            {"kind": "NOTES_LABEL", "origin": "SAME_PAGE", "heading_level": 2},
            {"kind": "OTHER", "origin": "OTHER_PAGE", "heading_level": None},
            {"kind": "OTHER", "origin": "UNKNOWN", "heading_level": None}])
        self.assertEqual(result["reported_dependency_counts"], {"TEMPLATE": 1, "MODULE": 1})
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))

    def test_empty_metadata_not_body_claim(self):
        data = payload()
        data["parse"]["tocdata"]["sections"] = []
        data["parse"]["templates"] = []
        result = inspect_chapter(ROW, data)
        self.assertEqual(result["reported_headings"], [])
        self.assertEqual(result["reported_dependency_total"], 0)

    def test_refuse_drift_or_malformed_inventory(self):
        for case in ("page", "revision", "title", "bool", "text", "toc", "sections",
                     "heading", "level", "origin", "templates", "duplicate", "ns", "warning"):
            with self.subTest(case=case):
                data = copy.deepcopy(payload())
                p = data["parse"]
                if case == "page": p["pageid"] += 1
                elif case == "revision": p["revid"] += 1
                elif case == "title": p["title"] += "x"
                elif case == "bool": p["revid"] = True
                elif case == "text": p["text"] = "PRIVATE_SENTINEL"
                elif case == "toc": del p["tocdata"]
                elif case == "sections": p["tocdata"]["sections"] = None
                elif case == "heading": p["tocdata"]["sections"][0]["line"] = []
                elif case == "level": p["tocdata"]["sections"][0]["hLevel"] = True
                elif case == "origin": p["tocdata"]["sections"][0]["fromTitle"] = 1
                elif case == "templates": del p["templates"]
                elif case == "duplicate": p["templates"].append(p["templates"][0])
                elif case == "ns": p["templates"][0]["ns"] = True
                elif case == "warning": data["warnings"] = "PRIVATE_SENTINEL"
                with self.assertRaises(ValueError) as error:
                    inspect_chapter(ROW, data)
                self.assertNotIn("PRIVATE_SENTINEL", str(error.exception))

    @patch("scriptorium.sakhalin_structure.replay")
    @patch("scriptorium.sakhalin_structure.load_pins", return_value=({}, ROW))
    def test_scope_and_request_contract(self, load, replay):
        def query(params):
            self.assertEqual(params, {"action": "parse", "oldid": "5800027",
                                      "prop": "tocdata|templates|revid", "parser": "legacy"})
            replay.assert_called_once()
            return payload()
        result = inventory(b"synthetic", query=query)
        self.assertEqual(result["chapter_count"], 1)
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertEqual(result["table_inventory"], "NOT_RUN")
        self.assertEqual(result["heading_attribution"], "UNVERIFIED")
        self.assertFalse(result["corpus_admitted"])
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(result))
        replay.side_effect = ValueError("pin drift")
        with self.assertRaises(ValueError):
            inventory(b"synthetic", query=lambda _: self.fail("unexpected parse"))

    @patch("scriptorium.sakhalin_structure.replay")
    @patch("scriptorium.sakhalin_structure.load_pins", return_value=({}, ROW))
    def test_provider_error_redacted(self, load, replay):
        def query(_):
            raise ValueError("PRIVATE_SENTINEL")
        with self.assertRaisesRegex(ValueError, "chapter 22, revision 5800027") as error:
            inventory(b"synthetic", query=query)
        self.assertNotIn("PRIVATE_SENTINEL", str(error.exception))


if __name__ == "__main__":
    unittest.main()
