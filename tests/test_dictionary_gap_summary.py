import itertools
import unittest
from random import Random
from unittest.mock import patch

from scriptorium.vocabulary import (
    UASZ_WINDOW_SIZES, _dictionary_vocabulary_summary, analyze_vocabulary,
    mean_unique_dictionary_words, normalize_dictionary_lexemes, vocabulary_lexemes,
)


class DictionaryGapSummaryTests(unittest.TestCase):
    def test_exhaustive_small_windows_match_independent_set_oracle(self):
        alphabet = ('а', 'б', 'в')
        sizes = (1, 2, 3, 5, 8)
        for length in range(7):
            for tokens in itertools.product(alphabet, repeat=length):
                for mask in range(8):
                    dictionary = frozenset(x for i, x in enumerate(alphabet) if mask & (1 << i))
                    expected = {}
                    for size in sizes:
                        counts = [len(set(tokens[i:i+size]) & dictionary)
                                  for i in range(length-size+1)]
                        expected[size] = sum(counts)/len(counts) if counts else None
                    self.assertEqual(_dictionary_vocabulary_summary(iter(tokens), dictionary, sizes),
                                     (len(set(tokens) & dictionary), len(set(tokens) - dictionary), expected))

    def test_production_sizes_match_existing_rolling_reference(self):
        random = Random(20261211)
        for length in (0, 2999, 3000, 3001, 9999, 10000, 10001, 99999, 100000, 100001, 110000):
            tokens = [random.choice(('кот', 'ёж', 'нет')) for _ in range(length)]
            if length:
                tokens[0] = 'край'
                tokens[-1] = 'край'
            for dictionary in (frozenset(), frozenset({'кот', 'край'}), frozenset(tokens)):
                expected = {size: mean_unique_dictionary_words(tokens, size, dictionary)
                            for size in UASZ_WINDOW_SIZES}
                self.assertEqual(_dictionary_vocabulary_summary(iter(tokens), dictionary, UASZ_WINDOW_SIZES),
                                 (len(set(tokens) & dictionary), len(set(tokens) - dictionary), expected))

    def test_text_analysis_uses_single_stream_without_materialized_tokens(self):
        text = 'Ёж КОТ е\u0308ж рок-н-ролл нет ' * 20001
        words = ['КОТ', 'е\u0308ж', 'рок-н-ролл', 'never']
        tokens = vocabulary_lexemes(text)
        dictionary = normalize_dictionary_lexemes(words)
        with patch('scriptorium.vocabulary.vocabulary_lexemes', side_effect=AssertionError('materialized tokens')), \
             patch('scriptorium.vocabulary.mean_unique_dictionary_words', side_effect=AssertionError('repeated windows')):
            result = analyze_vocabulary(text, dictionary_words=iter(words), dictionary_profile='test')
        self.assertEqual(result['unique_words'], 4)
        self.assertEqual(result['active_dictionary'], 3)
        self.assertEqual(result['active_nondictionary'], 1)
        for size in UASZ_WINDOW_SIZES:
            self.assertEqual(result[f'uasz_{size}'], mean_unique_dictionary_words(tokens, size, dictionary))


if __name__ == '__main__':
    unittest.main()
