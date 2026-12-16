from hashlib import sha1, sha256
import json
import unittest
from unittest.mock import patch

from scriptorium import veresaev_doctor_page_inventory as audit

VAR = '{{ВАР|{{nop}} SYNTHETIC_OLD|SYNTHETIC_NEW}}'


def wrap(body):
    return '<noinclude>header</noinclude>' + body + '<noinclude>footer</noinclude>'


def fixture(number):
    events = audit.expected_markers(number)
    out = [] if events and events[0][0] == 'begin' else [VAR]
    for kind, label in events:
        out.append(f'<section {kind}="{label}"/>')
        if kind == 'begin':
            out.append(VAR)
    return wrap(' '.join(out))


def routes():
    return [{'ordinal': n, 'single_literal_candidate': True, 'selectors': [{
        'candidate_range': list(interval),
        'section_label_sha256': {k: sha256(f's{n}'.encode()).hexdigest()
                                 for k in ('fromsection', 'tosection')}}]}
            for n, interval in enumerate(audit.RANGES)]


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.pages = audit.expected_pages()
        self.sources = {p['title']: fixture(p['physical_page']) for p in self.pages}
        self.records = {p['title']: dict(page_id=p['physical_page'],
            revision_id=1000 + p['physical_page'],
            revision_timestamp='2026-10-23T00:00:00Z',
            mediawiki_sha1=sha1(self.sources[p['title']].encode()).hexdigest())
            for p in self.pages}
        self.anchors = {p['physical_page']: tuple(self.records[p['title']][k]
            for k in audit.IDENTITY_KEYS) for p in self.pages
            if p['physical_page'] in audit.ANCHORS}

    def capture(self, route_rows=None):
        with patch.object(audit, 'ANCHORS', self.anchors):
            return audit.capture(metadata_fetcher=lambda _: self.records,
                pinned_fetcher=lambda batch: {p['title']: self.sources[p['title']] for p in batch},
                route_rows=routes() if route_rows is None else route_rows)

    def test_exact_coverage(self):
        self.assertEqual(len(self.pages), 181)
        self.assertEqual(audit.expected_markers(169), [('end', 's0'), ('begin', 's1')])
        self.assertEqual(audit.expected_markers(211), [('end', 's5')])
        self.assertEqual(audit.expected_markers(212), [('begin', 's6')])
        self.assertEqual(audit.expected_markers(345), [('end', 's22')])
        receipt = self.capture()
        self.assertEqual(receipt['marker_match_count'], 181)
        self.assertEqual(receipt['variant_candidate_count'], 181)
        self.assertEqual(sum(r['literal_variant_blocks'] for r in receipt['pages']), 201)
        self.assertNotIn('SYNTHETIC', json.dumps(receipt))
        self.assertFalse(receipt['effective_page_graph_verified'])
        self.assertFalse(receipt['corpus_admitted'])

    def test_structural_refusals(self):
        cases = [
            (169, fixture(169).replace('s0', 'secret'), 'marker_status', 'SECTION_SEQUENCE'),
            (169, fixture(169).replace('header', '<section begin="s1"/>'), 'marker_status', 'SECTION_SEQUENCE'),
            (169, fixture(169).replace(' <section begin', ' prose <section begin'), 'variant_status', 'BLOCK_OWNERSHIP'),
            (165, fixture(165).replace('<section', 'prose <section', 1), 'variant_status', 'BLOCK_OWNERSHIP'),
            (345, fixture(345).replace('<noinclude>footer', VAR + '<noinclude>footer'), 'variant_status', 'BLOCK_OWNERSHIP'),
            (170, wrap(VAR + VAR), 'variant_status', 'VAR_BLOCK_SHAPE'),
            (170, wrap('<nowiki>' + VAR + '</nowiki>'), 'marker_status', 'UNSUPPORTED_SCOPE'),
            (170, VAR, 'marker_status', 'PAGE_WRAPPER'),
        ]
        for n, raw, key, status in cases:
            with self.subTest(n=n, status=status):
                row = audit.inspect(n, raw)
                self.assertEqual(row[key], status)
                self.assertNotIn('secret', json.dumps(row))
                self.assertIsNone(row['literal_variant_blocks'])

    def test_reference_scope_counts(self):
        row = audit.inspect(170, wrap(VAR.replace('SYNTHETIC_NEW', '<ref>note</ref>'))
                            .replace('header', '<ref>outside</ref>'))
        self.assertEqual(row['raw_ref_openings'], 2)
        self.assertEqual(row['scoped_ref_openings'], 1)
        self.assertNotIn('note', json.dumps(row))

    def test_route_drift(self):
        rows = routes()
        rows[-1]['selectors'][0]['candidate_range'] = [341, 346]
        with self.assertRaisesRegex(ValueError, 'ROUTE_SELECTOR'):
            self.capture(rows)

    def test_accepted_anchor_drift(self):
        p = self.pages[169 - 165]
        self.records[p['title']]['revision_id'] = 99999
        with self.assertRaisesRegex(ValueError, 'ACCEPTED_ANCHOR_DRIFT'):
            self.capture()

    def test_inventory_and_replay_refusals(self):
        p = self.pages[1]['title']
        original = dict(self.records[p])
        for key, value, reason in [
            ('page_id', self.records[self.pages[0]['title']]['page_id'], 'PAGE_IDENTITY'),
            ('revision_id', True, 'PAGE_IDENTITY'),
            ('revision_timestamp', 'not-a-date', 'PAGE_TIMESTAMP'),
            ('mediawiki_sha1', 'bad', 'PAGE_DIGEST')]:
            with self.subTest(key=key):
                self.records[p] = {**original, key: value}
                with self.assertRaisesRegex(ValueError, reason):
                    self.capture()
        self.records[p] = original
        self.sources[p] += 'drift'
        with self.assertRaisesRegex(ValueError, 'REPLAY_DIGEST'):
            self.capture()
        del self.records[p]
        with self.assertRaisesRegex(ValueError, 'PAGE_INVENTORY'):
            self.capture()
