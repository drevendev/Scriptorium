import itertools
import unittest
from scriptorium.dialogue import author_remark_spans, dialogue_spans, narration_spans, paragraph_spans
from scriptorium.metrics import analyze_deterministic_metrics
from scriptorium.text import TextSpan, normalize_text, sentence_spans


class DialogueStreamingTests(unittest.TestCase):
    def test_explicit_alternating_remarks_and_offsets(self):
        text = '  Автор.\r\n— Привет, — сказал он. — Пока, — добавил он.\n—Без пробела.\n'
        normalized = normalize_text(text)
        remarks = author_remark_spans(text)
        self.assertEqual(tuple(span.text for span in remarks), ('сказал он.', 'добавил он.'))
        for span in (*paragraph_spans(text), *remarks):
            self.assertEqual(span, TextSpan(normalized[span.start:span.end], span.start, span.end))
        self.assertEqual(len(dialogue_spans(text)), 1)
        self.assertEqual(len(narration_spans(text)), 2)
        self.assertEqual(author_remark_spans('— Привет.'), ())
        self.assertEqual(author_remark_spans('— Без ремарки — '), ())
        for function in (paragraph_spans, dialogue_spans, narration_spans, author_remark_spans):
            self.assertEqual(function(' \r\n\t'), ())
            with self.assertRaises(TypeError):
                function(None)

    def test_scalar_metrics_match_public_span_oracles(self):
        def mean(spans):
            lengths = [len(s.text) for p in spans for s in sentence_spans(p.text)]
            return sum(lengths) / len(lengths) if lengths else None

        def nonspace(text):
            return sum(not c.isspace() for c in text)

        def percent(part, whole):
            return part * 100.0 / whole if whole else None

        parts = ('', '  ', 'Автор. Ещё!', '— Реплика, — сказал. — Ответ.',
                 '– Реплика — ремарка', '- Кто-то?', '—Без пробела.',
                 '«Речь», — сказал.', 'е\u0308\u2028— Ответ', '— \t— странно — ещё — конец')
        for left, right, join in itertools.product(parts, parts, ('\n', '\r\n', '\u2028')):
            text = left + join + right
            dialogue = dialogue_spans(text)
            count = sum(nonspace(p.text) for p in dialogue)
            remarks = sum(nonspace(p.text) for p in author_remark_spans(text))
            metrics = analyze_deterministic_metrics(text)['metrics']
            expected = {
                'mean_narration_sentence_length_chars': mean(narration_spans(text)),
                'mean_dialogue_sentence_length_chars': mean(dialogue),
                'share_percent': percent(count, nonspace(normalize_text(text))),
                'author_text_inside_dialogue_percent': percent(remarks, count),
            }
            for key, value in expected.items():
                self.assertEqual(metrics[f'fantlab.dialogue.{key}']['value'], value)


if __name__ == '__main__':
    unittest.main()
