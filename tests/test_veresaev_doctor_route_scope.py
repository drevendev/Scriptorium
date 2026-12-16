import json
from hashlib import sha1, sha256
import unittest
from scriptorium import veresaev_doctor_route_scope as scope


class RouteScopeTests(unittest.TestCase):
    def test_pins(self):
        rows = scope.identities()
        self.assertEqual(len(rows), 23)
        self.assertEqual(len({r["page_id"] for r in rows}), 23)
        self.assertEqual(len({r["revision_id"] for r in rows}), 23)
        self.assertEqual(rows[0]["revision_id"], 5760674)
        self.assertEqual(rows[-1]["revision_id"], 5760795)

    def test_literal_and_section(self):
        source = f'<pages index="{scope.SCAN}" from=341 to=345 tosection="A&amp;B"/>'
        result = scope.observe(source)
        self.assertTrue(result["single_literal_candidate"])
        row = result["selectors"][0]
        self.assertEqual(row["candidate_range"], [341, 345])
        self.assertEqual(row["section_label_sha256"], {"tosection": sha256(b"A&B").hexdigest()})
        self.assertTrue(scope.observe(f'<pages index="{scope.SCAN}" from=341 to=345/>')["single_literal_candidate"])

    def test_ambiguous_and_unknown(self):
        base = f'<pages index="{scope.SCAN}" from=341 to=345'
        for source in (base + ' exclude="342"/>', base + ' to=346/>',
                       base + ' onlysection="x" tosection="y"/>',
                       base.replace('345', '390') + '/>',
                       base.replace(scope.SCAN, 'other.pdf') + '/>',
                       base + ' onlysection="{{x}}"/>',
                       base + ' tosection=""/>',
                       base + ' tosection="SECRET" weird="SECRET"/>',
                       '<nowiki>' + base + '/></nowiki>',
                       '<!--' + base + '/>-->', base + '/>' + base + '/>'):
            with self.subTest(source=source):
                observed = scope.observe(source)
                self.assertFalse(observed["single_literal_candidate"])
                self.assertNotIn("SECRET", json.dumps(observed))

    def test_capture_binding_and_hold(self):
        raw = f'PRIVATE_SENTINEL <pages index="{scope.SCAN}" from=341 to=347/>'
        row = {**scope.identities()[-1], "mediawiki_sha1": sha1(raw.encode()).hexdigest()}
        receipt = scope.capture(rows=[row], fetcher=lambda _: {row["title"]: raw})
        self.assertEqual(receipt["final_route_candidate_pages_345_347"], [345, 346, 347])
        self.assertFalse(receipt["effective_page_graph_verified"])
        self.assertFalse(receipt["print_boundary_verified"])
        self.assertFalse(receipt["corpus_admitted"])
        self.assertEqual(receipt["character_threshold"], "NOT_RUN")
        self.assertNotIn("PRIVATE_SENTINEL", json.dumps(receipt))
        for bad in ({}, {row["title"]: raw + "x"}, {row["title"]: raw, "extra": raw}):
            with self.assertRaises(ValueError):
                scope.capture(rows=[row], fetcher=lambda _: bad)
