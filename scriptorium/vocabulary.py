"""Deterministic vocabulary metrics and rolling-window helpers.

``scriptorium-vocabulary-v1`` is an explicit inferred candidate for FantLab's
active-vocabulary family. It deliberately separates lexical normalization from
dictionary membership so a missing or unproven dictionary cannot silently become
compatibility evidence.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from hashlib import sha256
from itertools import islice
import json
from typing import Final
from unicodedata import normalize as normalize_unicode

from .text import _iter_word_texts_normalized, normalize_text


VOCABULARY_PROFILE: Final = "scriptorium-vocabulary-v1"
UASZ_WINDOW_SIZES: Final = (3000, 10000, 100000)


def normalize_lexeme(word: str) -> str:
    """Return the v1 lexical identity for one candidate word.

    The candidate normalizes to Unicode NFC before applying ``casefold()``. It does not
    lemmatize, fold ``ё`` into ``е``, or otherwise rewrite token text. Exact FantLab
    lexical identity remains a benchmark question.
    """

    if not isinstance(word, str):
        raise TypeError("word must be str")
    return normalize_unicode("NFC", word).casefold()


def vocabulary_lexemes(text: str) -> tuple[str, ...]:
    """Return normalized lexical identities in text order."""

    return tuple(_iter_vocabulary_lexemes(text))


def _iter_vocabulary_lexemes(text: str) -> Iterator[str]:
    """Yield the same lexical identities without materializing token spans or forms."""
    return _iter_vocabulary_lexemes_normalized(normalize_text(text))


def _iter_vocabulary_lexemes_normalized(normalized: str) -> Iterator[str]:
    """Stream v1 identities from already normalized text, without token offsets."""
    return (normalize_lexeme(word) for word in _iter_word_texts_normalized(normalized))


def _iter_dictionary_words(words: Iterable[str]) -> Iterator[str]:
    """Require a collection of lexemes, not a scalar text or binary buffer."""
    if isinstance(words, (str, bytes, bytearray, memoryview)):
        raise TypeError("dictionary must be an iterable of words, not scalar text or bytes")
    for word in words:
        if not isinstance(word, str):
            raise TypeError("dictionary words must be str")
        yield word


def normalize_dictionary_lexemes(words: Iterable[str]) -> frozenset[str]:
    """Normalize an explicit external dictionary lexeme collection."""

    # Build the immutable dependency directly instead of retaining a second
    # dictionary-sized hash table during the final freeze. Keep a StopIteration
    # from processing a member separate from legitimate input exhaustion:
    # PEP 479 would otherwise change the original exception into RuntimeError.
    normalization_error: StopIteration | None = None

    def normalized_words() -> Iterator[str]:
        nonlocal normalization_error
        for word in _iter_dictionary_words(words):
            try:
                candidate = word.strip()
                if candidate:
                    yield normalize_lexeme(candidate)
            except StopIteration as exc:
                normalization_error = exc
                return

    normalized = frozenset(normalized_words())
    if normalization_error is not None:
        raise normalization_error
    return normalized


def dictionary_lexemes_sha256(dictionary_lexemes: Iterable[str]) -> str:
    """Return the v1 digest without materializing the complete JSON byte string."""
    # The normalized dependency is already a frozenset of plain strings.
    # Avoid a second dictionary-sized hash table on this common path.
    # Keep validation and deduplication for all other iterable/member types.
    if type(dictionary_lexemes) is frozenset and all(type(word) is str for word in dictionary_lexemes):
        ordered = sorted(dictionary_lexemes)
    else:
        ordered = sorted(set(_iter_dictionary_words(dictionary_lexemes)))
    digest = sha256(b"[")
    batch_size = 1024
    for start in range(0, len(ordered), batch_size):
        if start:
            digest.update(b",")
        batch = json.dumps(
            ordered[start:start + batch_size],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        digest.update(batch[1:-1].encode("utf-8"))
    digest.update(b"]")
    return digest.hexdigest()


def _iter_rolling_unique_counts(
    lexemes: Iterable[str],
    window_size: int,
    *,
    dictionary_lexemes: frozenset[str] | set[str] | None = None,
) -> Iterator[int]:
    """Yield distinct counts from one pass, retaining at most one window."""
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    if isinstance(lexemes, Sequence) and len(lexemes) < window_size:
        return
    stream = iter(lexemes)
    window = deque(islice(stream, window_size))
    if len(window) < window_size:
        return

    dictionary = dictionary_lexemes
    counts: dict[str, int] = {}
    for lexeme in window:
        if dictionary is None or lexeme in dictionary:
            counts[lexeme] = counts.get(lexeme, 0) + 1

    yield len(counts)
    for incoming in stream:
        outgoing = window.popleft()
        window.append(incoming)
        # Replacing a form with itself changes positions, not multiplicities.
        # Always advance the deque, including for forms outside the dictionary.
        if incoming != outgoing:
            if dictionary is None or outgoing in dictionary:
                previous = counts[outgoing]
                if previous == 1:
                    del counts[outgoing]
                else:
                    counts[outgoing] = previous - 1
            if dictionary is None or incoming in dictionary:
                counts[incoming] = counts.get(incoming, 0) + 1
        yield len(counts)


def _validate_dictionary_window(window_size: int, dictionary_lexemes: frozenset[str] | set[str]) -> None:
    """Reject invalid dependencies and sizes even when no complete window exists."""
    if not isinstance(dictionary_lexemes, (set, frozenset)):
        raise TypeError("dictionary_lexemes must be an explicit set")
    if type(window_size) is not int or window_size <= 0:
        raise ValueError("window_size must be a positive integer")


def _iter_rolling_unique_dictionary_counts(
    lexemes: Sequence[str],
    window_size: int,
    dictionary_lexemes: frozenset[str] | set[str],
) -> Iterator[int]:
    """Yield dictionary-filtered counts without treating a missing dictionary as all forms."""
    _validate_dictionary_window(window_size, dictionary_lexemes)
    yield from _iter_rolling_unique_counts(
        lexemes, window_size, dictionary_lexemes=dictionary_lexemes
    )


def rolling_unique_dictionary_counts(
    lexemes: Sequence[str],
    window_size: int,
    dictionary_lexemes: frozenset[str] | set[str],
) -> tuple[int, ...]:
    """Materialize complete step-1 window counts for callers needing the series.

    The public series helper intentionally returns a tuple; scalar analysis
    below avoids materializing this potentially large tuple.
    """
    return tuple(_iter_rolling_unique_dictionary_counts(lexemes, window_size, dictionary_lexemes))


def mean_unique_dictionary_words(
    lexemes: Sequence[str],
    window_size: int,
    dictionary_lexemes: frozenset[str] | set[str],
) -> float | None:
    """Return the exact integer-sum mean of complete rolling-window counts.

    Sum integer counts before one final division, preserving the v1 scalar
    and floating-point result while using bounded counter space.
    """
    _validate_dictionary_window(window_size, dictionary_lexemes)
    window_count = len(lexemes) - window_size + 1
    if window_count <= 0:
        return None
    return sum(_iter_rolling_unique_dictionary_counts(
        lexemes, window_size, dictionary_lexemes
    )) / window_count


def _dictionary_vocabulary_summary(
    lexemes: Iterable[str],
    dictionary: frozenset[str],
    window_sizes: tuple[int, ...],
) -> tuple[int, int, dict[int, float | None]]:
    """Sum complete-window membership via gaps, retaining distinct forms only.

    For each observed dictionary form, a gap of g tokens without that form
    contributes max(0, g - w + 1) absent windows of width w. The prefix,
    internal gaps and suffix partition all windows not containing the form.
    Subtract their counts from the total possible form/window memberships.
    All arithmetic is integer until the same final division as the v1 mean.
    """
    last_seen: dict[str, int] = {}
    other: set[str] = set()
    absent = dict.fromkeys(window_sizes, 0)
    minimum = min(window_sizes)
    token_count = 0

    def record_gap(gap: int) -> None:
        if gap >= minimum:
            for size in window_sizes:
                if gap >= size:
                    absent[size] += gap - size + 1

    for token_count, lexeme in enumerate(lexemes, 1):
        if lexeme in dictionary:
            record_gap(token_count - last_seen.get(lexeme, 0) - 1)
            last_seen[lexeme] = token_count
        else:
            other.add(lexeme)
    for position in last_seen.values():
        record_gap(token_count - position)

    active = len(last_seen)
    means = {}
    for size in window_sizes:
        count = token_count - size + 1
        means[size] = (active * count - absent[size]) / count if count > 0 else None
    return active, len(other), means


def _resolve_dictionary_dependency(
    dictionary_words: Iterable[str] | None,
    dictionary_profile: str | None,
) -> tuple[frozenset[str] | None, dict[str, object] | None]:
    """Resolve and bind the same explicit dependency for scalar and series analysis."""
    if dictionary_words is None:
        if dictionary_profile is not None:
            raise ValueError("dictionary_profile requires dictionary_words")
        dictionary = None
        dependency = None
    else:
        if dictionary_profile is not None and not isinstance(dictionary_profile, str):
            raise TypeError("dictionary_profile must be str")
        if dictionary_profile is None or not dictionary_profile.strip():
            raise ValueError("dictionary_words require a non-empty dictionary_profile")
        profile = dictionary_profile.strip()
        try:
            profile.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("dictionary_profile must be valid UTF-8 text") from None
        dictionary = normalize_dictionary_lexemes(dictionary_words)
        dependency = {
            "profile": profile,
            "normalized_lexemes_sha256": dictionary_lexemes_sha256(dictionary),
            "lexeme_count": len(dictionary),
        }


    return dictionary, dependency


UASZ_DYNAMICS_PROFILE: Final = "scriptorium-uasz-3000-dynamics-v1"


def analyze_uasz_dynamics(
    text: str,
    *,
    dictionary_words: Iterable[str],
    dictionary_profile: str,
) -> dict[str, object]:
    """Return an opt-in, source-free series of complete 3,000-token windows.

    Index zero in counts corresponds to tokens [0, 3000); each next
    entry advances one token. All tokens occupy window positions, even
    those outside the dictionary. No incomplete windows are emitted.
    This inferred candidate does not reproduce an established FantLab
    plotting/aggregation policy. The explicit series uses O(window count)
    output space; token spans and whole-text lexeme tuples are not retained.
    """
    return _analyze_uasz_dynamics(
        text, dictionary_words=dictionary_words, dictionary_profile=dictionary_profile,
        collect_counts=None,
    )


def _analyze_uasz_dynamics(
    text: str,
    *,
    dictionary_words: Iterable[str],
    dictionary_profile: str,
    collect_counts: Callable[[Iterator[int]], tuple[Iterable[int], int, int]] | None,
) -> dict[str, object]:
    """Collect exact counts and their integer summary using the selected private sink."""
    if dictionary_words is None:
        raise ValueError("UASZ dynamics requires dictionary_words")
    dictionary, dependency = _resolve_dictionary_dependency(dictionary_words, dictionary_profile)
    assert dictionary is not None
    size = UASZ_WINDOW_SIZES[0]
    token_count = 0

    def counted_lexemes() -> Iterator[str]:
        nonlocal token_count
        for lexeme in _iter_vocabulary_lexemes(text):
            token_count += 1
            yield lexeme

    series = _iter_rolling_unique_counts(
        counted_lexemes(), size, dictionary_lexemes=dictionary
    )
    if collect_counts is None:
        counts = list(series)
        window_count, total = len(counts), sum(counts)
    else:
        counts, window_count, total = collect_counts(series)
    return {
        "profile": UASZ_DYNAMICS_PROFILE,
        "vocabulary_profile": VOCABULARY_PROFILE,
        "compatibility": "inferred",
        "dictionary_dependency": dependency,
        "window_size_words": size,
        "step_words": 1,
        "first_window_start_word_index": 0 if window_count else None,
        "word_count": token_count,
        "window_count": window_count,
        "counts": counts,
        "mean": total / window_count if window_count else None,
    }


def analyze_vocabulary(
    text: str,
    *,
    dictionary_words: Iterable[str] | None = None,
    dictionary_profile: str | None = None,
) -> dict[str, object]:
    """Return deterministic vocabulary values plus dependency identity.

    ``dictionary_words`` and ``dictionary_profile`` are an all-or-nothing pair.
    Without them, the surface-form unique-word count remains available while
    dictionary-dependent FantLab fields are ``None`` rather than guessed.
    """

    def lexemes() -> Iterator[str]:
        yield from _iter_vocabulary_lexemes(text)

    return _analyze_vocabulary_lexemes(
        lexemes(), dictionary_words=dictionary_words, dictionary_profile=dictionary_profile
    )


def _analyze_vocabulary_lexemes(
    lexemes: Iterable[str],
    *,
    dictionary_words: Iterable[str] | None = None,
    dictionary_profile: str | None = None,
) -> dict[str, object]:
    """Aggregate a single stream of already normalized v1 lexical identities."""
    dictionary, dependency = _resolve_dictionary_dependency(dictionary_words, dictionary_profile)

    if dictionary is None:
        unique_count = len(frozenset(lexemes))
        active_dictionary = None
        active_nondictionary = None
        uasz = {size: None for size in UASZ_WINDOW_SIZES}
    else:
        active_dictionary, active_nondictionary, uasz = _dictionary_vocabulary_summary(
            lexemes, dictionary, UASZ_WINDOW_SIZES
        )
        unique_count = active_dictionary + active_nondictionary

    return {
        "profile": VOCABULARY_PROFILE,
        "dictionary_dependency": dependency,
        "unique_words": unique_count,
        "active_dictionary": active_dictionary,
        "active_nondictionary": active_nondictionary,
        "uasz_3000": uasz[3000],
        "uasz_10000": uasz[10000],
        "uasz_100000": uasz[100000],
    }
