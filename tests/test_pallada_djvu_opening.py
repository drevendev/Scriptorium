import unittest
from hashlib import sha256
from scriptorium.pallada_djvu_opening import inspect_page, diagnose, normalized_token


class OpeningTest(unittest.TestCase):
    def test_historical_and_offset(self):
        anchor = sha256('кот, спит'.encode()).hexdigest()
        prefix = 'Заголовок\n  '
        payload = (prefix + 'Котъ,\nспитъ.').encode()
        self.assertEqual(inspect_page(payload, 12, anchor, 2)['matches'], [])
        payload = (prefix + 'Котъ,\nспитъ').encode()
        hits = inspect_page(payload, 12, anchor, 2)['matches']
        self.assertEqual(hits, [{'start_codepoint': len(prefix),
                                 'end_codepoint_exclusive': len(payload.decode()),
                                 'start_utf8_byte': len(prefix.encode()), 'line_start': True}])

    def test_internal_sign(self):
        self.assertEqual(normalized_token('Съездъ'), 'съезд')
        self.assertEqual(normalized_token('съезд'), 'съезд')

    def test_repeated_hits(self):
        anchor = sha256(b'a b').hexdigest()
        hits = inspect_page(b'a b a b', 12, anchor, 2)['matches']
        self.assertEqual([x['start_codepoint'] for x in hits], [0, 4])
        self.assertFalse(hits[1]['line_start'])

    def test_missing_and_scope(self):
        receipt = diagnose({11: b'', 12: b'abc', 13: b''})
        self.assertEqual(receipt['status'], 'NO_MATCH')
        self.assertFalse(receipt['scan_anchor_verified'])
        self.assertEqual(receipt['body_selection'], 'NOT_RUN')
        with self.assertRaises(ValueError):
            diagnose({12: b''})

    def test_invalid_utf8(self):
        with self.assertRaises(UnicodeError):
            inspect_page(b'\xff', 12)
