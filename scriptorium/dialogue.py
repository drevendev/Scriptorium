"""Deterministic candidate dialogue segmentation for Russian prose.

This module implements ``scriptorium-dialogue-v1``. The rules are explicit
inferred candidates, not a claim that FantLab uses the same segmentation.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Final
import re

from .text import TextSpan, normalize_text


DIALOGUE_PROFILE: Final = "scriptorium-dialogue-v1"
DIALOGUE_MARKERS: Final = ("—", "–", "-")

_INTERNAL_SEPARATOR_RE = re.compile(r"(?<!\s)\s+[—–-]\s+")


def paragraph_spans(text: str) -> tuple[TextSpan, ...]:
    """Return non-blank LF-delimited paragraph/line spans into normalized text."""

    return tuple(_iter_paragraph_spans(text))


def _iter_paragraph_spans(text: str) -> Iterator[TextSpan]:
    """Share the v1 paragraph scanner without collecting spans."""
    yield from _iter_paragraph_spans_normalized(normalize_text(text))


def _iter_paragraph_spans_normalized(normalized: str) -> Iterator[TextSpan]:
    """Scan nonblank paragraphs in an already normalized text-v1 string."""
    start = 0

    while True:
        newline = normalized.find("\n", start)
        end = len(normalized) if newline == -1 else newline
        span = _trimmed_span(normalized, start, end)
        if span is not None:
            yield span

        if newline == -1:
            break
        start = newline + 1


def dialogue_spans(text: str) -> tuple[TextSpan, ...]:
    """Return paragraph spans classified as dialogue under the v1 candidate rule.

    A non-blank paragraph is dialogue only when its first content character is
    one of ``—``, ``–`` or ``-`` and that marker is immediately followed by
    whitespace. Quoted speech without a leading paragraph dash is deliberately
    not classified as dialogue by this profile.
    """

    return tuple(span for span in _iter_paragraph_spans(text) if _is_dialogue(span))


def narration_spans(text: str) -> tuple[TextSpan, ...]:
    """Return paragraph spans not classified as dialogue by the v1 candidate."""

    return tuple(span for span in _iter_paragraph_spans(text) if not _is_dialogue(span))


def author_remark_spans(text: str) -> tuple[TextSpan, ...]:
    """Return candidate author-remarker spans embedded inside dialogue paragraphs.

    After the leading dialogue marker, internal whitespace-dash-whitespace
    separators partition the paragraph into alternating speech and author-text
    segments: speech → author → speech → author... . Only the author segments
    are returned. This deliberately simple rule makes the inference inspectable;
    Russian dialogue punctuation contains cases that FantLab may parse
    differently.
    """

    normalized = normalize_text(text)
    return tuple(
        remark
        for paragraph in _iter_paragraph_spans_normalized(normalized)
        if _is_dialogue(paragraph)
        for remark in _iter_author_remarks(normalized, paragraph)
    )


def _iter_author_remarks(normalized: str, paragraph: TextSpan) -> Iterator[TextSpan]:
    """Yield alternating author spans in one known dialogue paragraph."""
    body_start = paragraph.start + 1
    while body_start < paragraph.end and normalized[body_start].isspace():
        body_start += 1

    segment_start = None
    for separator in _INTERNAL_SEPARATOR_RE.finditer(normalized, body_start, paragraph.end):
        if segment_start is None:
            segment_start = separator.end()
        else:
            span = _trimmed_span(normalized, segment_start, separator.start())
            if span is not None:
                yield span
            segment_start = None
    if segment_start is not None:
        span = _trimmed_span(normalized, segment_start, paragraph.end)
        if span is not None:
            yield span


def _is_dialogue(span: TextSpan) -> bool:
    return (
        len(span.text) >= 2
        and span.text[0] in DIALOGUE_MARKERS
        and span.text[1].isspace()
    )


def _trimmed_span(text: str, start: int, end: int) -> TextSpan | None:
    segment = text[start:end]
    if not segment.strip():
        return None

    left_trim = len(segment) - len(segment.lstrip())
    right_trimmed_length = len(segment.rstrip())
    trimmed_start = start + left_trim
    trimmed_end = start + right_trimmed_length
    return TextSpan(text[trimmed_start:trimmed_end], trimmed_start, trimmed_end)
