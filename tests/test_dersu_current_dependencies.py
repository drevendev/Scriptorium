import json
import unittest

from scriptorium.dersu_current_dependencies import dependency_keys, dependency_report, observe_latest


def page(title="Template:Private", ns=10, pid=7, rid=8):
    return {"title": title, "ns": ns, "pageid": pid, "lastrevid": rid,
            "revisions": [{"revid": rid, "timestamp": "2026-01-01T00:00:00Z",
                           "sha1": "a" * 40}]}


class CurrentDependencyTest(unittest.TestCase):
    def test_exact_lookup_and_privacy(self):
        requests = []
        def query(params):
            requests.append(params)
            return {"query": {"pages": [page()]}}
        keys = dependency_keys([{"ns": 10, "title": "Template:Private"}])
        result = dependency_report([({"ordinal": 1}, keys), ({"ordinal": 2}, keys)],
                                   query=query)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["rvprop"], "ids|timestamp|sha1")
        self.assertNotIn("redirects", requests[0])
        self.assertEqual(result["unique_reported_dependencies"], 1)
        self.assertEqual(result["chapters"][1]["dependencies"][0]["revision_id"], 8)
        self.assertEqual(result["effective_dependency_revisions"], "NOT_VERIFIED")
        self.assertNotIn("Private", json.dumps(result))

    def test_missing_and_redirect_are_not_effective(self):
        keys = {(10, "Template:Private"), (10, "Template:Missing")}
        missing = {"ns": 10, "title": "Template:Missing", "missing": True}
        rows = observe_latest(keys, query=lambda _: {"query": {"pages": [
            {**page(), "redirect": True}, missing]}})
        self.assertEqual(rows[(10, "Template:Missing")]["status"], "MISSING_AT_LOOKUP")
        self.assertEqual(rows[(10, "Template:Private")]["status"],
                         "REDIRECT_REVISION_OBSERVED_TARGET_UNRESOLVED")

    def test_refuse_drift_and_partial_results(self):
        keys = {(10, "Template:Private")}
        for pages in ([], [page(ns=828)], [page(title="Other")],
                      [{**page(), "lastrevid": 99}],
                      [{**page(), "revisions": [{"revid": 8, "sha1": "bad"}]}]):
            with self.subTest(pages=pages):
                with self.assertRaises(ValueError):
                    observe_latest(keys, query=lambda _: {"query": {"pages": pages}})
        with self.assertRaises(ValueError):
            observe_latest(keys, query=lambda _: {"continue": {}, "query": {"pages": [page()]}})

    def test_refuse_duplicate_and_ambiguous_names(self):
        item = {"ns": 10, "title": "Template:Private"}
        for deps in ([item, item], [{"ns": True, "title": "x"}],
                     [{"ns": 10, "title": "a|b"}]):
            with self.subTest():
                with self.assertRaises(ValueError):
                    dependency_keys(deps)

    def test_empty_control_no_request(self):
        self.assertEqual(observe_latest(set(), query=lambda _: self.fail("unexpected request")), {})
