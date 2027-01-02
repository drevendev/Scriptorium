import json
import unittest

from scriptorium.dersu_note_template_control import (
    audit, check_inventory, PIN, TITLE, CONTEXT,
)


HTML = (
    '<div><sup class="reference" id="cite_ref-1"><a href="#cite_note-1">[1]</a></sup>'
    '<sup class="reference" id="cite_ref-2"><a href="#cite_note-1">[1]</a></sup>'
    '<sup class="reference" id="cite_ref-3"><a href="#cite_note-2">[изд. 1]</a></sup>'
    '<ol class="references"><li id="cite_note-1">'
    '<a href="#cite_ref-1">a</a><a href="#cite_ref-2">b</a>PRIVATE_PAYLOAD</li></ol>'
    '<ol class="references"><li id="cite_note-2"><a href="#cite_ref-3">c</a></li></ol></div>'
)


def inventory():
    return {"profile": "scriptorium-dersu-reported-current-dependencies-v1",
            "chapter_count": 30, "effective_dependency_revisions": "NOT_VERIFIED",
            "chapters": [{"ordinal": n, "dependencies": [dict(PIN)] if n != 25 else []}
                         for n in range(1, 31)]}


def metadata(rid=PIN["revision_id"]):
    return {"query": {"pages": [{
        "title": TITLE, "ns": 10, "pageid": PIN["page_id"], "lastrevid": rid,
        "revisions": [{"revid": rid, "timestamp": PIN["revision_timestamp"],
                       "sha1": PIN["mediawiki_sha1"]}],
    }]}}


def provider(calls, *, wrong_group=False, drift=False, missing_template=False, warning=False):
    def query(params):
        calls.append(params)
        if params["action"] == "query":
            return metadata(PIN["revision_id"] + int(drift and len(calls) > 1))
        template = "{{Примечания" in params["text"]
        html = HTML.replace("[изд. 1]", "[other 1]") if template and wrong_group else HTML
        return {"parse": {"title": CONTEXT, "text": html,
                          "templates": [{"ns": 10, "title": TITLE}]
                          if template and not missing_template else [],
                          "parsewarnings": ["unexpected"] if warning else []}}
    return query


class NoteTemplateControlTest(unittest.TestCase):
    def run_audit(self, calls, **kwargs):
        return audit(json.dumps(inventory()).encode(), query=provider(calls, **kwargs))

    def test_native_and_template_with_bracketed_pin(self):
        calls = []
        report = self.run_audit(calls)
        self.assertEqual([x["action"] for x in calls], ["query", "parse", "parse", "query"])
        self.assertEqual(report["status"], "SYNTHETIC_STRUCTURE_MATCH")
        self.assertEqual(report["chapters_reporting_pinned_template"], 29)
        self.assertEqual(report["effective_dependency_revisions"], "NOT_VERIFIED")
        self.assertFalse(report["corpus_admitted"])
        self.assertNotIn("PRIVATE_PAYLOAD", json.dumps(report))
        self.assertNotIn("cite_ref-", json.dumps(report))

    def test_wrong_group_with_same_counts_is_difference(self):
        report = self.run_audit([], wrong_group=True)
        self.assertEqual(report["status"], "SYNTHETIC_STRUCTURE_DIFFERS")
        self.assertEqual(report["lanes"][1]["graph"]["status"], "CARDINALITIES_MATCH")

    def test_drift_or_missing_reported_template_refused(self):
        for kwargs in ({"drift": True}, {"missing_template": True}, {"warning": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.run_audit([], **kwargs)

    def test_inventory_coverage_and_pin_refused(self):
        for index, replacement in ((0, []), (24, [dict(PIN)]),
                                   (0, [{**PIN, "revision_id": 99}]), (0, [PIN, PIN])):
            candidate = inventory()
            candidate["chapters"][index]["dependencies"] = replacement
            with self.subTest(index=index), self.assertRaises(ValueError):
                check_inventory(candidate)
