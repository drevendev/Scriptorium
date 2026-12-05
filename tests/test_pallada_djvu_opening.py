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


class ScanLocalizationTest(unittest.TestCase):
    def test_literal_and_normalized_hits_are_separate(self):
        from scriptorium.pallada_djvu_opening import inspect_window
        literal = sha256('Котъ, спит'.encode()).hexdigest()
        normalized = sha256('кот, спит'.encode()).hexdigest()
        pages = {11: b'', 12: 'Котъ,\nспит'.encode(), 13: 'кот, спит кот, спит'.encode()}
        rows = inspect_window(pages, 12, 0, 2, literal, normalized)['pages']
        self.assertEqual([(len(r['literal_matches']), len(r['normalized_matches'])) for r in rows],
                         [(0, 0), (1, 1), (0, 2)])
        self.assertEqual(rows[1]['literal_matches'][0]['start_utf8_byte'], 0)

    def test_partial_window_refuses_punctuation_drift(self):
        from scriptorium.pallada_djvu_opening import inspect_window
        literal = sha256('Котъ, спит'.encode()).hexdigest()
        normalized = sha256('кот, спит'.encode()).hexdigest()
        rows = inspect_window({12: 'Котъ спит'.encode()}, 12, 0, 2, literal, normalized)['pages']
        self.assertEqual(rows[0]['literal_matches'], [])
        self.assertEqual(rows[0]['normalized_matches'], [])

    def test_scan_receipt_is_source_free_and_deterministic(self):
        import json
        from scriptorium.pallada_djvu_opening import diagnose_scan
        pages = {11: b'', 12: b'SYNTHETIC_PRIVATE_SENTINEL', 13: b''}
        result = diagnose_scan(pages)
        self.assertEqual(result['baseline'], diagnose(pages))
        self.assertEqual(result, diagnose_scan(pages))
        self.assertEqual([(r['reference_physical_page'], r['reference_token_start'], r['width'])
                          for r in result['windows']], [(12, i, 4) for i in range(5)] + [(13, 0, 5)])
        self.assertNotIn('SYNTHETIC_PRIVATE_SENTINEL', json.dumps(result))
        self.assertFalse(result['admitted_for_calibration'])
        self.assertEqual(result['body_selection'], 'NOT_RUN')
        with self.assertRaises(ValueError):
            diagnose_scan({12: b''})
