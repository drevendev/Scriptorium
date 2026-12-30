"""Deterministic text normalization and structural segmentation.

This module implements Scriptorium's first *inferred* text profile. It is a
versioned candidate, not a claim that FantLab uses the same rules.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
import re
import unicodedata


NORMALIZATION_PROFILE = "scriptorium-text-v1"

_WORD_RE = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*", re.UNICODE)
# A failed maximal terminator run cannot contain a successful suffix: every
# suffix has the same following quote/bracket run and whitespace/end test.
# Do not retry at every character of a long non-boundary punctuation run.
_SENTENCE_END_RE = re.compile(r'''(?<![.!?…])[.!?…]+(?:["'»”’)\]]+)?(?=\s|$)''', re.UNICODE)


@dataclass(frozen=True, slots=True)
class TextSpan:
    """A half-open span into normalized text."""

    text: str
    start: int
    end: int


def normalize_text(text: str) -> str:
    """Return text normalized by the ``scriptorium-text-v1`` profile.

    The profile intentionally does only transformations that are explicit and
    easy to reproduce: CRLF/CR line endings become LF and Unicode is composed
    with NFC. Whitespace other than line endings, punctuation, case and quote
    style are preserved.
    """

    if not isinstance(text, str):
        raise TypeError("text must be str")
    canonical_newlines = text.replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", canonical_newlines)


def word_tokens(text: str) -> tuple[TextSpan, ...]:
    """Return candidate word tokens with offsets into normalized text.

    Unicode letters and decimal digits form token bodies. Internal ASCII
    apostrophe, right single quotation mark and hyphen are retained when they
    connect two token bodies. Underscores and surrounding punctuation split
    tokens.
    """

    return tuple(_iter_word_tokens(text))


def _iter_word_tokens(text: str) -> Iterator[TextSpan]:
    """Share the v1 tokenizer without retaining all spans for aggregate callers."""
    return _iter_word_tokens_normalized(normalize_text(text))


def _iter_word_tokens_normalized(normalized: str) -> Iterator[TextSpan]:
    """Tokenize text already normalized with text-v1."""
    return (
        TextSpan(match.group(0), match.start(), match.end())
        for match in _WORD_RE.finditer(normalized)
    )


def _iter_word_texts_normalized(normalized: str) -> Iterator[str]:
    """Stream word text with the same v1 regex, without allocating spans."""
    return (match.group(0) for match in _WORD_RE.finditer(normalized))


def sentence_spans(text: str) -> tuple[TextSpan, ...]:
    """Return deterministic candidate sentence spans.

    A sentence boundary is a run of ``.``, ``!``, ``?`` or ``…`` optionally
    followed by closing quotes/brackets, when the run is followed by whitespace
    or end-of-text. Leading/trailing whitespace is excluded from each span.
    Remaining non-whitespace tail text is returned as a final span.

    This deliberately does not guess abbreviation rules or FantLab's hidden
    sentence-boundary behavior.
    """

    return tuple(_iter_sentence_spans(text))


def _iter_sentence_spans(text: str) -> Iterator[TextSpan]:
    """Share text-v1 sentence segmentation with scalar aggregation callers."""
    yield from _iter_sentence_spans_normalized(normalize_text(text))


def _iter_sentence_spans_normalized(normalized: str) -> Iterator[TextSpan]:
    """Segment an already normalized text-v1 string."""
    cursor = 0

    for match in _SENTENCE_END_RE.finditer(normalized):
        span = _trimmed_sentence_span(normalized, cursor, match.end())
        if span is not None:
            yield span
        cursor = match.end()

    span = _trimmed_sentence_span(normalized, cursor, len(normalized))
    if span is not None:
        yield span


def _trimmed_sentence_span(text: str, start: int, end: int) -> TextSpan | None:
    # Large sentences and unpunctuated tails can otherwise allocate multiple
    # full-sized copies just to remove a few separator characters. Bound the
    # Python-level scan; unusually long whitespace runs use the C-backed
    # fallback below. Keep the existing path for ordinary short spans.
    if end - start >= 4096 and type(text) is str:
        left_limit = min(end, start + 64)
        while start < left_limit and text[start].isspace():
            start += 1
        right_limit = max(start, end - 64)
        while end > right_limit and text[end - 1].isspace():
            end -= 1
        if start == end:
            return None
        if not text[start].isspace() and not text[end - 1].isspace():
            return TextSpan(text[start:end], start, end)

    segment = text[start:end]
    if not segment.strip():
        return None

    left_trim = len(segment) - len(segment.lstrip())
    right_trimmed_length = len(segment.rstrip())
    trimmed_start = start + left_trim
    trimmed_end = start + right_trimmed_length
    return TextSpan(text[trimmed_start:trimmed_end], trimmed_start, trimmed_end)
