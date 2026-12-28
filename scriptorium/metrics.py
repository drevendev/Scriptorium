"""Deterministic FantLab-shaped metric extraction.

The profiles in this module are explicit *inferred* candidates for FantLab-visible
general, dialogue, vocabulary and punctuation metrics. Public metric names do not imply
reproduced parity.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from hashlib import sha256
import re
from typing import Final

from .dialogue import (
    DIALOGUE_PROFILE,
    _is_dialogue,
    _iter_author_remarks,
    _iter_paragraph_spans_normalized,
)
from .text import (
    NORMALIZATION_PROFILE,
    _iter_sentence_spans,
    _iter_sentence_spans_normalized,
    _iter_word_tokens_normalized,
    normalize_text,
)
from .vocabulary import VOCABULARY_PROFILE, _analyze_vocabulary_lexemes, normalize_lexeme


METRIC_PROFILE: Final = "scriptorium-metrics-v4"
PUNCTUATION_PROFILE: Final = "scriptorium-punctuation-v2"
SCHEMA_VERSION: Final = "scriptorium-deterministic-metrics-v4"
METRIC_CONTRACT_ID: Final = "fantlab-2022-v1"

PUNCTUATION_KEYS: Final = (
    "comma",
    "period",
    "dash",
    "exclamation",
    "question",
    "ellipsis",
    "exclamation_ellipsis",
    "question_ellipsis",
    "triple_exclamation",
    "question_exclamation",
    "quote",
    "parentheses",
    "colon",
    "semicolon",
)

_METRIC_DEFINITIONS: Final = {
    "fantlab.general.characters": ("characters", "public_surface", "inferred"),
    "fantlab.general.words": ("words", "public_surface", "inferred"),
    "scriptorium.general.sentences": ("sentences", "scriptorium_extension", "extension"),
    "fantlab.general.mean_word_length_chars": (
        "characters/word",
        "public_surface",
        "inferred",
    ),
    "fantlab.general.mean_sentence_length_chars": (
        "characters/sentence",
        "public_surface",
        "inferred",
    ),
    "fantlab.dialogue.mean_narration_sentence_length_chars": (
        "characters/sentence",
        "public_surface",
        "inferred",
    ),
    "fantlab.dialogue.mean_dialogue_sentence_length_chars": (
        "characters/sentence",
        "public_surface",
        "inferred",
    ),
    "fantlab.dialogue.share_percent": ("percent", "public_surface", "inferred"),
    "fantlab.dialogue.author_text_inside_dialogue_percent": (
        "percent",
        "public_surface",
        "inferred",
    ),
    "fantlab.vocabulary.unique_words": ("words", "public_definition", "inferred"),
    "fantlab.vocabulary.active_dictionary": ("words", "public_definition", "inferred"),
    "fantlab.vocabulary.active_nondictionary": ("words", "public_definition", "inferred"),
    "fantlab.vocabulary.uasz_3000": (
        "unique_dictionary_words/window",
        "public_definition",
        "inferred",
    ),
    "fantlab.vocabulary.uasz_10000": (
        "unique_dictionary_words/window",
        "public_definition",
        "inferred",
    ),
    "fantlab.vocabulary.uasz_100000": (
        "unique_dictionary_words/window",
        "public_definition",
        "inferred",
    ),
}

# Presentation and imported-report validation share the extraction contract.
# Only currently registered metrics are listed; independently versioned future
# Scriptorium extensions are handled separately by the local HTML renderer.
METRIC_DEFINITIONS: Final = {
    **_METRIC_DEFINITIONS,
    **{
        f"fantlab.punctuation.{key}.per_1000_words": (
            "occurrences/1000_words", "public_surface", "inferred"
        )
        for key in PUNCTUATION_KEYS
    },
}

_MULTI_PUNCTUATION: Final = (
    ("question_ellipsis", "?.."),
    ("question_ellipsis", "?…"),
    ("exclamation_ellipsis", "!.."),
    ("exclamation_ellipsis", "!…"),
    ("triple_exclamation", "!!!"),
    ("question_exclamation", "?!"),
    ("ellipsis", "..."),
    ("ellipsis", "…"),
)
_SINGLE_PUNCTUATION: Final = {
    ",": "comma",
    ".": "period",
    "-": "dash",
    "‐": "dash",
    "‑": "dash",
    "‒": "dash",
    "–": "dash",
    "—": "dash",
    "!": "exclamation",
    "?": "question",
    "\"": "quote",
    "«": "quote",
    "»": "quote",
    "“": "quote",
    "”": "quote",
    "„": "quote",
    "(": "parentheses",
    ":": "colon",
    ";": "semicolon",
}


# Alternation order preserves the v2 greedy scanner's compound precedence.
# Non-punctuation spans are skipped in the regex engine, not in a Python loop.
_PUNCTUATION_EVENTS = {**_SINGLE_PUNCTUATION, **{token: key for key, token in _MULTI_PUNCTUATION}}
_PUNCTUATION_RE = re.compile(
    "|".join(re.escape(token) for _, token in _MULTI_PUNCTUATION)
    + "|[" + re.escape("".join(_SINGLE_PUNCTUATION)) + "]"
)


def analyze_deterministic_metrics(
    text: str,
    *,
    dictionary_words: Iterable[str] | None = None,
    dictionary_profile: str | None = None,
) -> dict[str, object]:
    """Return the versioned deterministic metric artifact for ``text``.

    All FantLab-namespaced values are compatibility candidates. They remain
    ``inferred`` until source-matched benchmarks satisfy the project gate.
    Dictionary-dependent vocabulary values are ``None`` unless an explicit
    dictionary lexeme collection and profile identity are supplied together.
    """

    normalized = normalize_text(text)
    word_count = word_characters = 0

    def counted_lexemes() -> Iterator[str]:
        nonlocal word_count, word_characters
        for token in _iter_word_tokens_normalized(normalized):
            word_count += 1
            word_characters += len(token.text)
            yield normalize_lexeme(token.text)

    vocabulary = _analyze_vocabulary_lexemes(
        counted_lexemes(),
        dictionary_words=dictionary_words,
        dictionary_profile=dictionary_profile,
    )
    sentence_characters, sentence_count = _sentence_totals((normalized,), already_normalized=True)

    narration_characters = narration_count = 0
    dialogue_sentence_characters = dialogue_count = 0
    dialogue_characters = author_remark_characters = 0
    for paragraph in _iter_paragraph_spans_normalized(normalized):
        # A trimmed substring of the NFC/LF input is already normalized.
        characters, count = _sentence_totals((paragraph.text,), already_normalized=True)
        if _is_dialogue(paragraph):
            dialogue_sentence_characters += characters
            dialogue_count += count
            dialogue_characters += _non_whitespace_count(paragraph.text)
            author_remark_characters += sum(
                _non_whitespace_count(remark.text)
                for remark in _iter_author_remarks(normalized, paragraph)
            )
        else:
            narration_characters += characters
            narration_count += count
    non_whitespace_characters = _non_whitespace_count(normalized)

    metrics: dict[str, dict[str, object]] = {
        "fantlab.general.characters": _metric(len(normalized), "fantlab.general.characters"),
        "fantlab.general.words": _metric(word_count, "fantlab.general.words"),
        "scriptorium.general.sentences": _metric(
            sentence_count, "scriptorium.general.sentences"
        ),
        "fantlab.general.mean_word_length_chars": _metric(
            _safe_mean(word_characters, word_count),
            "fantlab.general.mean_word_length_chars",
        ),
        "fantlab.general.mean_sentence_length_chars": _metric(
            _safe_mean(sentence_characters, sentence_count),
            "fantlab.general.mean_sentence_length_chars",
        ),
        "fantlab.dialogue.mean_narration_sentence_length_chars": _metric(
            _safe_mean(narration_characters, narration_count),
            "fantlab.dialogue.mean_narration_sentence_length_chars",
        ),
        "fantlab.dialogue.mean_dialogue_sentence_length_chars": _metric(
            _safe_mean(dialogue_sentence_characters, dialogue_count),
            "fantlab.dialogue.mean_dialogue_sentence_length_chars",
        ),
        "fantlab.dialogue.share_percent": _metric(
            _percent(dialogue_characters, non_whitespace_characters),
            "fantlab.dialogue.share_percent",
        ),
        "fantlab.dialogue.author_text_inside_dialogue_percent": _metric(
            _percent(author_remark_characters, dialogue_characters),
            "fantlab.dialogue.author_text_inside_dialogue_percent",
        ),
        "fantlab.vocabulary.unique_words": _metric(
            vocabulary["unique_words"], "fantlab.vocabulary.unique_words"
        ),
        "fantlab.vocabulary.active_dictionary": _metric(
            vocabulary["active_dictionary"], "fantlab.vocabulary.active_dictionary"
        ),
        "fantlab.vocabulary.active_nondictionary": _metric(
            vocabulary["active_nondictionary"], "fantlab.vocabulary.active_nondictionary"
        ),
        "fantlab.vocabulary.uasz_3000": _metric(
            vocabulary["uasz_3000"], "fantlab.vocabulary.uasz_3000"
        ),
        "fantlab.vocabulary.uasz_10000": _metric(
            vocabulary["uasz_10000"], "fantlab.vocabulary.uasz_10000"
        ),
        "fantlab.vocabulary.uasz_100000": _metric(
            vocabulary["uasz_100000"], "fantlab.vocabulary.uasz_100000"
        ),
    }

    counts = _punctuation_counts_normalized(normalized)
    for key in PUNCTUATION_KEYS:
        metric_id = f"fantlab.punctuation.{key}.per_1000_words"
        unit, definition_evidence, compatibility_status = METRIC_DEFINITIONS[metric_id]
        metrics[metric_id] = {
            "value": _per_1000(counts[key], word_count),
            "unit": unit,
            "definition_evidence": definition_evidence,
            "compatibility_status": compatibility_status,
            "raw_count": counts[key],
        }

    return {
        "schema_version": SCHEMA_VERSION,
        "metric_contract_id": METRIC_CONTRACT_ID,
        "profiles": {
            "normalization": NORMALIZATION_PROFILE,
            "metrics": METRIC_PROFILE,
            "dialogue": DIALOGUE_PROFILE,
            "vocabulary": VOCABULARY_PROFILE,
            "punctuation": PUNCTUATION_PROFILE,
        },
        "dependencies": {
            "vocabulary_dictionary": vocabulary["dictionary_dependency"],
        },
        "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
        "metrics": metrics,
    }


def punctuation_counts(text: str) -> dict[str, int]:
    """Count punctuation events under ``scriptorium-punctuation-v2``.

    Multi-character surface patterns are greedily consumed before single-character
    events, so one glyph run cannot inflate both a compound and its component metrics.
    Ellipsis accepts either ``...`` or U+2026. Dash-family glyphs U+2010 through U+2014
    remain dash candidates. ASCII hyphen-minus is also a dash candidate except when the
    exact glyph is retained inside a ``scriptorium-text-v1`` word token; in that lexical
    connector role it is not simultaneously counted as punctuation. Quote glyphs are
    counted individually. ``parentheses`` counts opening ``(`` glyphs as candidate pair
    events; unmatched closing glyphs do not increment it.

    The lexical-hyphen exclusion is an internally consistent Scriptorium inference, not
    a recovered FantLab rule. FantLab's public methodology names punctuation frequencies
    and labels the public ``-`` row as ``тире`` but does not publish its hyphen/dash
    classifier.
    """

    return _punctuation_counts_normalized(normalize_text(text))


def _is_token_internal_ascii_hyphen(normalized: str, offset: int) -> bool:
    """Classify a known ASCII hyphen by the text-v1 adjacent body characters."""
    return (
        0 < offset < len(normalized) - 1
        and normalized[offset - 1].isalnum()
        and normalized[offset + 1].isalnum()
    )


def _punctuation_counts_normalized(normalized: str) -> dict[str, int]:
    """Count events in already normalized text with one punctuation scan."""
    counts = {key: 0 for key in PUNCTUATION_KEYS}
    # ASCII hyphens are singleton matches, so classify them at their offsets
    # rather than normalizing and scanning again for lexical hyphens.
    for match in _PUNCTUATION_RE.finditer(normalized):
        token = match.group(0)
        if token == "-" and _is_token_internal_ascii_hyphen(normalized, match.start()):
            continue
        counts[_PUNCTUATION_EVENTS[token]] += 1
    return counts


def _iter_token_internal_ascii_hyphen_offsets(text: str) -> Iterator[int]:
    """Yield lexical ASCII hyphens in normalized text order.

    In text-v1, a token body consists of Unicode alphanumeric characters.
    An ASCII hyphen is a connector iff both immediate neighbors
    are body characters. Search only hyphens; keep the stream independent
    of the scalar word pass and avoid constructing any word spans.
    """
    normalized = normalize_text(text)
    offset = normalized.find("-")
    while offset != -1:
        if _is_token_internal_ascii_hyphen(normalized, offset):
            yield offset
        offset = normalized.find("-", offset + 1)


def _token_internal_ascii_hyphen_offsets(text: str) -> frozenset[int]:
    return frozenset(_iter_token_internal_ascii_hyphen_offsets(text))


def _sentence_totals(
    texts: Iterable[str], *, already_normalized: bool = False
) -> tuple[int, int]:
    """Return total sentence characters and count without retaining sentence spans."""
    spans = _iter_sentence_spans_normalized if already_normalized else _iter_sentence_spans
    total = count = 0
    for text in texts:
        for sentence in spans(text):
            total += len(sentence.text)
            count += 1
    return total, count


def _non_whitespace_count(text: str) -> int:
    return sum(1 for character in text if not character.isspace())


def _metric(value: int | float | None, metric_id: str) -> dict[str, object]:
    unit, definition_evidence, compatibility_status = METRIC_DEFINITIONS[metric_id]
    return {
        "value": value,
        "unit": unit,
        "definition_evidence": definition_evidence,
        "compatibility_status": compatibility_status,
    }


def _safe_mean(total: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return total / denominator


def _percent(part: int, whole: int) -> float | None:
    if whole == 0:
        return None
    return part * 100.0 / whole


def _per_1000(count: int, word_count: int) -> float | None:
    if word_count == 0:
        return None
    return count * 1000.0 / word_count
