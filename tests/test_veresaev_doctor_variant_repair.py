import json
import unittest

from scriptorium.veresaev_doctor_variant_repair import (
    LAYOUT, candidate_receipt, repair_block,
)


class VariantRepairTests(unittest.TestCase):
    def test_separate_layout_without_deletion(self):
        variant = '{{ВАР|Старое.|Новое.}}'
        raw = variant + '\n ' + LAYOUT
        self.assertEqual(repair_block(168, raw), (variant, '\n ' + LAYOUT))
        receipt = candidate_receipt(168, raw)
        self.assertEqual(receipt['original_characters'],
                         receipt['candidate_characters'] + receipt['retained_layout_characters'])
        self.assertEqual(receipt['removed_original_characters'], 0)
        self.assertNotIn('Старое', json.dumps(receipt, ensure_ascii=False))

    def test_add_only_outer_close(self):
        raw = ('{{ВАР|{{перенос2|на|чало}} Тест. {{перенос|ко|нец}}'
               '| {{перенос2|на|чало}} Пример. {{перенос|ко|нец}}')
        self.assertEqual(repair_block(293, raw), (raw + '}}', ''))
        row = candidate_receipt(293, raw)
        self.assertEqual(row['candidate_characters'], len(raw) + 2)
        self.assertEqual(row['removed_original_characters'], 0)
        self.assertEqual(row['rendered_equivalence'], 'NOT_RUN')
        self.assertNotIn('Пример', json.dumps(row, ensure_ascii=False))

    def test_layout_refusals(self):
        variant = '{{ВАР|А|Б}}'
        for raw in (variant, variant + ' ' + LAYOUT, variant + '  {{---|width=24%}}',
                    variant + ' X' + LAYOUT, variant + '  ' + LAYOUT + 'X',
                    '{{ВАР|А|Б|В}}  ' + LAYOUT, '{{ВАР| |Б}}  ' + LAYOUT,
                    '{{ВАР|{{unknown}}|Б}}  ' + LAYOUT):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                repair_block(168, raw)

    def test_unclosed_refusals(self):
        raw = ('{{ВАР|{{перенос2|а|б}} Тест. {{перенос|в|г}}'
               '| {{перенос2|а|б}} Пример. {{перенос|в|г}}')
        for altered in (raw + '}}', raw + 'X', raw.replace('перенос2', 'other', 1),
                        raw.replace('Тест.', '{{unknown}}'), raw.replace('Тест.', '...'),
                        raw.replace('|а|б', '|1|б', 1), raw.replace('| Пример', '|| Пример'),
                        raw.replace('}}| ', '}}|| '), raw.replace('Пример.', '<ref>note</ref>')):
            with self.subTest(altered=altered), self.assertRaises(ValueError):
                repair_block(293, altered)
        with self.assertRaisesRegex(ValueError, 'UNSUPPORTED_PAGE'):
            repair_block(292, raw)


if __name__ == '__main__':
    unittest.main()
