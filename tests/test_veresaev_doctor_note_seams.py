import json
import unittest
from unittest.mock import patch
from scriptorium.veresaev_doctor_note_seams import (
    AuditRefusal, PINS, SEP, capture, note_blocks, verify,
)


def var(a, b=None):
    return '{{ВАР|' + a + SEP + (a if b is None else b) + '}}'


def fixture():
    result = {233: note_blocks(var('<ref>one</ref><ref>two</ref>')),
              295: note_blocks(var('<ref>other</ref>'))}
    for left, right, key in ((290, 291, 's14'), (308, 309, 's16')):
        result[left] = note_blocks(var(f'<ref name="{key}">private {{{{перенос|сло|во}}}}</ref>'))
        result[right] = note_blocks(var(f'<ref follow="{key}">{{{{перенос2|сло|во}}}} private</ref>'))
    return result


class NoteSeamsTest(unittest.TestCase):
    def test_two_seams_and_controls(self):
        result = verify(fixture())
        self.assertEqual([x['literal_word_seams_matched'] for x in result], [2, 2])
        self.assertNotIn('private', json.dumps(result))
        self.assertNotIn('s14', json.dumps(result))

    def test_refusals(self):
        for source in (var('<ref name="s14"/>'), var('<ref group="x">a</ref>'),
                       var('<ref> </ref>'), var('<ref><ref>x</ref></ref>'),
                       var('<ref>missing'), '{{ВАР|<ref>x</ref>|<ref>x</ref>}}',
                       var('{{nested', '}}'), var('<ref>x</ref>' + SEP + 'extra')):
            with self.subTest(source=source), self.assertRaises(ValueError):
                note_blocks(source)

    def test_blank_comment_separator_whitespace(self):
        for sep in ('<!-- -->|<!-- -->', '<!--\n-->\r\n|\t<!--\t-->',
                    '<!-- -->\u00a0|\n <!-- -->'):
            source = '{{ВАР|<ref>one</ref>' + sep + '<ref>two</ref>}}'
            self.assertEqual(note_blocks(source), [[(None, None, 'one')],
                                                  [(None, None, 'two')]])

    def test_separator_shape_refusals(self):
        for body, reason in (
            ('a|b', 'VAR_SEPARATOR_MISSING'),
            ('a<!--x-->|<!-- -->b', 'VAR_SEPARATOR_MISSING'),
            ('a<!-- -->|x<!-- -->b', 'VAR_SEPARATOR_MISSING'),
            ('a<!-- -->|<!-- -->b<!-- -->|<!-- -->c', 'VAR_SEPARATOR_AMBIGUOUS'),
            ('{{x|a<!-- -->|<!-- -->b}}|c', 'VAR_BRANCH_DEPTH'),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                note_blocks('{{ВАР|' + body + '}}')

    def test_bad_seam(self):
        for source in (var('<ref follow="s16">{{перенос2|сло|во}} private</ref>'),
                       var('<ref follow="s14">{{перенос2|сло|ва}} private</ref>'),
                       var('<ref name="s14">{{перенос2|сло|во}} private</ref>'),
                       var('<ref follow="s14">private</ref>'),
                       var('<ref follow="s14">{{перенос2|сло|во}} private</ref>', '<ref>x</ref>')):
            data = fixture()
            data[291] = note_blocks(source)
            with self.subTest(source=source), self.assertRaises(ValueError):
                verify(data)

    def test_missing_page_and_changed_control(self):
        data = fixture()
        del data[233]
        with self.assertRaises(ValueError):
            verify(data)
        data = fixture()
        data[233] = note_blocks(var('<ref>x</ref>'))
        with self.assertRaises(ValueError):
            verify(data)

    def test_exact_capture_refusal_context(self):
        def wrong_bytes(rows):
            return {r['title']: 'private source content' for r in rows}

        with self.assertRaisesRegex(AuditRefusal, r'^PAGE 233 REPLAY_DIGEST$'):
            capture(wrong_bytes)

        def unavailable(rows):
            raise RuntimeError('private provider response')

        with self.assertRaisesRegex(AuditRefusal, r'^FETCH PINNED_REVISIONS$'):
            capture(unavailable)
        with self.assertRaisesRegex(AuditRefusal, r'^FETCH REPLAY_INVENTORY$'):
            capture(lambda rows: {})

    def test_capture_parser_error_is_redacted(self):
        from hashlib import sha1
        raw = '<noinclude></noinclude>' + var('<ref>one</ref><ref>two</ref>') + '<noinclude></noinclude>'
        pins = dict(PINS)
        pins[233] = (*PINS[233][:3], sha1(raw.encode()).hexdigest())
        with patch('scriptorium.veresaev_doctor_note_seams.PINS', pins), patch(
            'scriptorium.veresaev_doctor_note_seams.note_blocks',
            side_effect=ValueError('private parser response'),
        ):
            with self.assertRaisesRegex(AuditRefusal, r'^PAGE 233 UNCLASSIFIED$'):
                capture(lambda rows: {r['title']: raw for r in rows})

    def test_seam_refusal_has_exact_pair_and_branch(self):
        data = fixture()
        data[291][1][0] = ('follow', 's14', '{{перенос2|сло|ва}} private')
        with self.assertRaisesRegex(AuditRefusal, r'^SEAM 290-291 BRANCH 1 NOTE_WORD_SEAM$'):
            verify(data)
