import copy
import json
from pathlib import Path
import unittest

from scriptorium.dersu_modern_pinned_replay import load_receipt, replay

MANIFEST = Path(__file__).resolve().parents[1] / "corpus/dersu-modern-source-revisions.json"


def provider_fixture(raw):
    receipt = json.loads(raw)
    return {"query": {"pages": [
        {"pageid": row["page_id"], "title": row["title"], "ns": 0,
         "revisions": [{"revid": row["revision_id"], "parentid": 1,
                        "timestamp": row["revision_timestamp"], "sha1": row["mediawiki_sha1"]}]}
        for row in reversed([receipt["index"], *receipt["chapters"]])
    ]}}


class DersuPinnedReplayTests(unittest.TestCase):
    def setUp(self):
        self.raw = MANIFEST.read_bytes()
        self.payload = provider_fixture(self.raw)

    def test_exact_pins_metadata_only_and_reordered_response(self):
        requests = []
        def query(params):
            requests.append(params)
            return self.payload
        result = replay(self.raw, query=query)
        self.assertEqual(len(load_receipt(self.raw)), 31)
        self.assertEqual(result["verified_metadata_records"], 31)
        self.assertEqual(result["literary_body"], "NOT_RUN")
        self.assertEqual(result["editorial_rights"], "UNVERIFIED")
        self.assertEqual(result["fantlab_input_identity"], "UNKNOWN")
        self.assertFalse(result["corpus_admitted"])
        self.assertEqual(requests, [{
            "action": "query", "prop": "revisions",
            "revids": "|".join(str(row["revision_id"]) for row in load_receipt(self.raw)),
            "rvprop": "ids|timestamp|sha1",
        }])

    def test_modified_receipt_refused_before_network(self):
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            replay(self.raw + b" ", query=lambda _: self.fail("unexpected network call"))

    def test_provider_drift(self):
        for case in ("missing", "extra", "duplicate", "page", "title", "revision",
                     "timestamp", "digest", "content", "redirect", "warning", "badrevids",
                     "continue", "boolean"):
            with self.subTest(case=case):
                payload = copy.deepcopy(self.payload)
                pages = payload["query"]["pages"]
                first = pages[0]
                revision = first["revisions"][0]
                if case == "missing":
                    pages.pop()
                elif case == "extra":
                    pages.append(copy.deepcopy(first))
                elif case == "duplicate":
                    pages[-1] = copy.deepcopy(first)
                elif case == "page":
                    first["pageid"] += 1
                elif case == "title":
                    first["title"] += " extra"
                elif case == "revision":
                    revision["revid"] = -1
                elif case == "timestamp":
                    revision["timestamp"] = "2026-01-01T00:00:00Z"
                elif case == "digest":
                    revision["sha1"] = "0" * 40
                elif case == "content":
                    revision["content"] = "synthetic text"
                elif case == "redirect":
                    first["redirect"] = True
                elif case == "warning":
                    payload["warnings"] = {}
                elif case == "badrevids":
                    payload["query"]["badrevids"] = {}
                elif case == "continue":
                    payload["continue"] = {}
                else:
                    first["pageid"] = True
                with self.assertRaises(ValueError):
                    replay(self.raw, query=lambda _: payload)
