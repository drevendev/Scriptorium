"""Descriptive contiguous-window surface-form richness (not FantLab UASZ)."""
from __future__ import annotations

from hashlib import sha256

from .text import NORMALIZATION_PROFILE, normalize_text
from .vocabulary import VOCABULARY_PROFILE, vocabulary_lexemes, rolling_unique_dictionary_counts

PROFILE = "scriptorium-contiguous-lexical-windows-v1"
DEFAULT_WINDOW = 1000


def summarize(lexemes, window_size: int = DEFAULT_WINDOW) -> dict:
    """Summarize every complete step-one window; never emit individual counts or forms."""
    if type(window_size) is not int or not 1 <= window_size <= 100000:
        raise ValueError("window size must be an integer from 1 to 100000")
    counts = rolling_unique_dictionary_counts(lexemes, window_size, set(lexemes))
    total = sum(counts)
    return {
        "window_count": len(counts),
        "sum_distinct_forms": total,
        "min_distinct_forms": min(counts) if counts else None,
        "max_distinct_forms": max(counts) if counts else None,
        "mean_distinct_forms": round(total / len(counts), 6) if counts else None,
        "status": "OBSERVED" if counts else "INSUFFICIENT_TOKENS",
    }


def build_report(left: str, right: str, window_size: int = DEFAULT_WINDOW) -> dict:
    from .analyze import MAX_ANALYSIS_BYTES, REPRESENTATIVE_CHARACTERS

    def witness(text):
        if type(text) is not str or len(text.encode("utf-8")) > MAX_ANALYSIS_BYTES:
            raise ValueError("input must be bounded UTF-8 text")
        normalized = normalize_text(text)
        lexemes = vocabulary_lexemes(normalized)
        return {
            "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
            "characters_including_spaces": len(normalized),
            "word_tokens": len(lexemes),
            "distinct_forms": len(set(lexemes)),
            "meets_300000_character_floor": len(normalized) >= REPRESENTATIVE_CHARACTERS,
            "summary": summarize(lexemes, window_size),
        }

    a, b = witness(left), witness(right)
    x, y = (w["summary"]["mean_distinct_forms"] for w in (a, b))
    return {
        "profile": PROFILE,
        "compatibility_status": "extension",
        "normalization_profile": NORMALIZATION_PROFILE,
        "vocabulary_profile": VOCABULARY_PROFILE,
        "dictionary_dependency": None,
        "window_word_tokens": window_size,
        "window_step_tokens": 1,
        "window_policy": "complete contiguous windows only; all normalized surface forms",
        "left": a,
        "right": b,
        "right_minus_left_mean_forms": None if x is None or y is None else round(y - x, 6),
        "corpus_admission": "NOT_VERIFIED",
        "public_release_ready": False,
        "scientific_boundary": "Overlapping windows are dependent descriptive observations, not confidence estimates, author attribution, or FantLab dictionary-filtered UASZ. Short texts are nonrepresentative.",
    }
