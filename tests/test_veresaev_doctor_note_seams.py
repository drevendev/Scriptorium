import json
import unittest
from scriptorium.veresaev_doctor_note_seams import note_blocks, verify, SEP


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
