import copy
import unittest

from scriptorium.sakhalin_pinned_revisions import DEFAULT_MANIFEST, load_pins, replay


class SakhalinPinnedMetadataTests(unittest.TestCase):
    def setUp(self):
        self.raw = DEFAULT_MANIFEST.read_bytes()
        rows = load_pins(self.raw)
        self.pages = [
            {"pageid": row["page_id"], "title": row["title"], "ns": 0,
             "revisions": [{"revid": row["revision_id"], "parentid": 0,
                            "timestamp": row["revision_timestamp"],
                            "sha1": row["mediawiki_sha1"]}]}
            for row in reversed(rows)
        ]

    def test_exact_pins_without_content(self):
        def query(params):
            self.assertEqual(params["rvprop"], "ids|timestamp|sha1")
            self.assertNotIn("titles", params)
            self.assertEqual(set(map(int, params["revids"].split("|"))),
                             {p["revisions"][0]["revid"] for p in self.pages})
            return {"batchcomplete": True, "query": {"pages": self.pages}}
        result = replay(self.raw, query=query)
        self.assertEqual(result["verified_metadata_records"], 24)
        self.assertEqual(result["verified_chapters"], 23)
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertFalse(result["corpus_admitted"])

    def test_refuse_mutated_manifest_before_network(self):
        with self.assertRaises(ValueError):
            replay(self.raw + b" ", query=lambda _: self.fail("unexpected network"))

    def test_refuse_drift(self):
        for case in ("missing", "duplicate", "page", "title", "revision", "date",
                     "sha1", "redirect", "content", "extra", "bool", "badrevids"):
            with self.subTest(case=case):
                pages = copy.deepcopy(self.pages)
                page = pages[0]
                rev = page["revisions"][0]
                result = {"pages": pages}
                if case == "missing":
                    pages.pop()
                elif case == "duplicate":
                    pages[1] = page
                elif case == "page":
                    page["pageid"] += 1
                elif case == "title":
                    page["title"] += "x"
                elif case == "revision":
                    rev["revid"] = 1
                elif case == "date":
                    rev["timestamp"] = "2020-01-01T00:00:00Z"
                elif case == "sha1":
                    rev["sha1"] = "0" * 40
                elif case == "redirect":
                    page["redirect"] = True
                elif case == "content":
                    rev["slots"] = {"main": {"content": "synthetic"}}
                elif case == "extra":
                    pages.append(page)
                elif case == "bool":
                    rev["revid"] = True
                elif case == "badrevids":
                    result["badrevids"] = {"1": {"revid": 1}}
                with self.assertRaises(ValueError):
                    replay(self.raw, query=lambda _: {"query": result})
