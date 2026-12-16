import json
from hashlib import sha1, sha256
import unittest
from scriptorium import veresaev_doctor_page_seams as audit

VAR = '{{ВАР|{{nop}} PRIVATE_A|PRIVATE_B}}'


def wrap(body):
    return '<noinclude>head</noinclude>' + body + '<noinclude>foot</noinclude>'


def fixture(n):
    if n == 169:
        return wrap(VAR + '<section end="s0"/> <section begin="s1"/>' + VAR)
    if n == 341:
        return wrap(VAR + '<section end="s21"/> <!-- gap --> <section begin="s22"/>' + VAR)
    if n == 345:
        return wrap(VAR + '<section end="s22"/>')
    return wrap(VAR)


class SeamTests(unittest.TestCase):
    def test_exact_shapes(self):
        for n in audit.PAGES:
            result = audit.inspect_page(n, fixture(n))
            self.assertEqual(result['literal_variant_blocks'], 2 if n in (169, 341) else 1)
            self.assertNotIn('PRIVATE', json.dumps(result))

    def test_refusals(self):
        bad = [fixture(169).replace('s0', 's9'), fixture(169).replace('s1', 's0'),
               fixture(169).replace(' <section', ' prose <section'),
               fixture(169).replace('<section end="s0"/>', '<!--<section end="s0"/>-->'),
               fixture(169).replace(VAR, VAR + VAR, 1), fixture(169).replace('}}', '}', 1),
               fixture(169).replace('head', '<section begin="s1"/>'),
               fixture(169).replace('head', '<noinclude>extra</noinclude>'),
               fixture(169).replace('PRIVATE_A', '<nowiki>PRIVATE_A</nowiki>')]
        for source in bad:
            with self.subTest(source=source), self.assertRaises(ValueError):
                audit.inspect_page(169, source)
        with self.assertRaises(ValueError):
            audit.inspect_page(345, wrap(VAR + '<section end="s22"/>' + VAR))
        with self.assertRaises(ValueError):
            audit.inspect_page(346, wrap(VAR + '<section begin="s22"/>'))

    def test_identity_and_digest(self):
        pages = []
        for n, rid in audit.PAGES.items():
            raw = fixture(n)
            pages.append({'title': f'Страница:{audit.SCAN}/{n}', 'pageid': n,
                          'revisions': [{'revid': rid, 'timestamp': '2026-10-23T00:00:00Z',
                                         'sha1': sha1(raw.encode()).hexdigest(),
                                         'slots': {'main': {'content': raw}}}]})
        query = lambda _: {'query': {'pages': pages}}
        self.assertEqual(len(audit.capture_pages(query)), 4)
        pages[0]['revisions'][0]['slots']['main']['content'] += 'x'
        with self.assertRaises(ValueError):
            audit.capture_pages(query)

    def test_route_binding(self):
        rows = []
        for n, interval in audit.ROUTES.items():
            digest = sha256(f's{n}'.encode()).hexdigest()
            rows.append({'ordinal': n, 'single_literal_candidate': True, 'selectors': [
                {'candidate_range': interval, 'section_label_sha256': {'fromsection': digest, 'tosection': digest}}]})
        audit.verify_routes(rows)
        rows[-1]['selectors'][0]['candidate_range'] = [341, 346]
        with self.assertRaises(ValueError):
            audit.verify_routes(rows)
