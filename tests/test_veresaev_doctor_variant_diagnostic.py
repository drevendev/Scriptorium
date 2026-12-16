import json
import unittest
from scriptorium.veresaev_doctor_variant_diagnostic import describe_block


class VariantDiagnosticTests(unittest.TestCase):
    def test_exact_and_nested(self):
        row = describe_block('{{ВАР|{{nop}} OLD|NEW}}')
        self.assertEqual(row['brace_status'], 'BALANCED')
        self.assertEqual(row['top_level_templates'], [dict(kind='VAR_EXACT', characters=23,
            depth_one_literal_pipes=2, maximum_depth=2)])
        self.assertEqual([x['characters'] for x in row['outside_regions']], [0, 0])

    def test_multiple_and_outside(self):
        row = describe_block('Я {{ вар |A|B}} — {{OTHER|C}}!')
        self.assertEqual([x['kind'] for x in row['top_level_templates']], ['VAR_NONEXACT', 'OTHER'])
        self.assertEqual([x['characters'] for x in row['outside_regions']], [2, 3, 1])
        self.assertEqual(row['outside_regions'][0]['letters'], 1)
        self.assertEqual(row['outside_regions'][1]['punctuation'], 1)
        self.assertEqual(row['outside_regions'][2]['punctuation'], 1)

    def test_plain_and_literal_pipes(self):
        row = describe_block('a|b')
        self.assertEqual(row['outside_literal_pipes'], 1)
        self.assertEqual(row['top_level_templates'], [])
        self.assertEqual(row['outside_regions'][0]['letters'], 2)

    def test_refusals(self):
        for block, status in [('{{{secret}}}', 'TRIPLE_OPENING_UNRESOLVED'),
                              ('{{ВАР|secret', 'UNCLOSED_TEMPLATE'),
                              ('secret}}', 'UNMATCHED_CLOSE')]:
            with self.subTest(status=status):
                row = describe_block(block)
                self.assertEqual(row['brace_status'], status)
                self.assertEqual(row['outside_regions'], [])
                self.assertEqual(row['top_level_templates'], [])
                self.assertNotIn('secret', json.dumps(row))
        with self.assertRaisesRegex(ValueError, 'TEMPLATE_LIMIT'):
            describe_block('{{A}}' * 65)

    def test_no_prose_or_template_names(self):
        row = describe_block('PRIVATE {{SECRET_TEMPLATE|PRIVATE}} PRIVATE')
        self.assertNotIn('PRIVATE', json.dumps(row))
        self.assertNotIn('SECRET_TEMPLATE', json.dumps(row))


if __name__ == '__main__':
    unittest.main()
