import json
import unittest
from scriptorium.pallada_opening_divergence import diagnose_divergence, digest


class OpeningDivergenceTest(unittest.TestCase):
    prefix = "one two three four five six"

    def probe(self, suffix, *, page11=b'', page13=b''):
        prefix = self.prefix.split()
        pages = {11: page11, 12: (self.prefix + " " + suffix).encode(), 13: page13}
        return diagnose_divergence(pages, str.casefold, digest(prefix + ['seventh', 'eighth']),
                                   prefix6=digest(prefix), prefix7=digest(prefix + ['seventh']))

    def kinds(self, suffix):
        return [[m['comparison'] for m in p['matches']] for p in self.probe(suffix)['prefix_results']]

    def test_exact(self):
        self.assertEqual(self.kinds('seventh eighth'), [['EXACT'], ['EXACT']])

    def test_line_wrap(self):
        self.assertEqual(self.kinds('sev-\nenth eighth'), [['LINE_WRAP_HYPHEN'], ['LINE_WRAP_HYPHEN']])
        self.assertEqual(self.kinds('sev\nenth eighth'), [['LINE_WRAP_NO_HYPHEN'], ['LINE_WRAP_NO_HYPHEN']])
        self.assertEqual(self.kinds('seventh eig-\nhth'), [['EXACT'], ['LINE_WRAP_HYPHEN']])
        self.assertEqual(self.kinds('sev- enth eighth'), [[], []])
        self.assertEqual(self.kinds('sev--\nenth eighth'), [[], []])

    def test_punctuation(self):
        self.assertEqual(self.kinds('seventh, eighth'), [['EDGE_PUNCTUATION'], ['EDGE_PUNCTUATION']])
        self.assertEqual(self.kinds('— seventh eighth'), [['STANDALONE_PUNCTUATION'], ['STANDALONE_PUNCTUATION']])
        self.assertEqual(self.kinds('unrelated seventh eighth'), [[], []])
        self.assertEqual(self.kinds('sev,enth eighth'), [[], []])

    def test_no_multi_edit(self):
        self.assertEqual(self.kinds('seventh, eighth.'), [['EDGE_PUNCTUATION'], []])
        self.assertEqual(self.kinds('sev-\nenth eighth.'), [['LINE_WRAP_HYPHEN'], []])

    def test_scope_and_ambiguity(self):
        self.assertEqual(self.probe('seventh eighth', page13=self.prefix.encode())['prefix_results'], [])
        with self.assertRaises(ValueError):
            diagnose_divergence({12: b''}, str.casefold, 'x')
        with self.assertRaises(UnicodeError):
            self.probe('seventh eighth', page11=b'\xff')
        self.assertEqual(self.probe('')['prefix_results'][0]['status'], 'UNRESOLVED')

    def test_offsets_and_privacy(self):
        result = self.probe('PRIVATE_SENTINEL eighth')
        self.assertEqual(result['start_codepoint'], 0)
        self.assertEqual(result['prefix6_matches'], 1)
        self.assertNotIn('PRIVATE_SENTINEL', json.dumps(result))
        self.assertEqual(result['body_selection'], 'NOT_RUN')
        self.assertFalse(result['admitted_for_calibration'])
        self.assertEqual(result, self.probe('PRIVATE_SENTINEL eighth'))

    def test_utf8_offset(self):
        prefix = self.prefix.split()
        result = diagnose_divergence({11: b'', 12: ('я ' + self.prefix + ' seventh eighth').encode(), 13: b''},
                                     str.casefold, digest(prefix + ['seventh', 'eighth']),
                                     prefix6=digest(prefix), prefix7=digest(prefix + ['seventh']))
        self.assertEqual((result['start_codepoint'], result['start_utf8_byte']), (2, 3))
        self.assertEqual(result['prefix_results'][1]['matches'][0]['end_codepoint_exclusive'],
                         len('я ' + self.prefix + ' seventh eighth'))
