"""Provider-neutral FantLab-shaped POS metrics.

The profile in this module consumes pylem-style runtime POS candidate strings, but it
does not select a homonym or recover information lost by the public pylem adapter.
Every FantLab-shaped value is an explicit inferred candidate until source-matched
benchmarks demonstrate parity.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from hashlib import sha256
from itertools import islice
import json
from typing import Final

from .text import NORMALIZATION_PROFILE, normalize_text, sentence_spans, word_tokens

POS_PROFILE: Final = "scriptorium-pos-v1"
POS_SCHEMA_VERSION: Final = "scriptorium-pos-metrics-v1"
POS_MAPPING_CONTRACT: Final = "aot-pylem-0.0.18-to-fantlab-2022-v1"
MAX_POSITION: Final = 20
FANTLAB_POS_BUCKETS: Final = (
    "noun", "adjective", "verb", "pronoun_noun", "pronoun_adjective",
    "pronoun_predicative", "cardinal", "ordinal", "adverb", "predicative",
    "preposition", "conjunction", "interjection", "introductory_word", "particle",
    "participle", "gerund",
)
DIRECT_RUNTIME_TO_BUCKET: Final = {
    "A": "adjective", "V": "verb", "P": "pronoun_noun",
    "PA": "pronoun_adjective", "P-PRED": "pronoun_predicative", "NA": "ordinal",
    "ADV": "adverb", "PRED": "predicative", "PREP": "preposition",
    "CONJ": "conjunction", "INT": "interjection", "INP": "introductory_word",
    "PARTICLE": "particle", "PARTICIPLE": "participle", "ADV_PARTICIPLE": "gerund",
}


def _require_runtime_collection(values: Iterable) -> Iterable:
    """Reject scalar text/binary containers before iterating POS rows or codes."""
    if isinstance(values, (str, bytes, bytearray, memoryview)):
        raise TypeError("runtime POS candidates must be collections, not scalar text or bytes")
    return values


def resolve_runtime_pos(candidates: Iterable[str]) -> str | None:
    """Resolve a token only when every runtime analysis maps to one direct bucket."""
    values = tuple(_require_runtime_collection(candidates))
    if any(not isinstance(value, str) for value in values):
        raise TypeError("runtime POS candidates must be strings")
    if not values:
        return None
    mapped: list[str] = []
    for runtime_pos in values:
        bucket = DIRECT_RUNTIME_TO_BUCKET.get(runtime_pos)
        if bucket is None:
            return None
        mapped.append(bucket)
    first = mapped[0]
    return first if all(bucket == first for bucket in mapped) else None


def _resolve_runtime_candidates(
    candidates: Iterable[Iterable[str]], expected_count: int,
) -> tuple[list[str | None], str]:
    """Resolve rows and hash canonical JSON without retaining the runtime matrix."""
    digest = sha256(b"[")
    resolved: list[str | None] = []
    rows = iter(_require_runtime_collection(candidates))
    while True:
        batch = tuple(tuple(_require_runtime_collection(row)) for row in islice(rows, 1024))
        if not batch:
            break
        if len(resolved) + len(batch) > expected_count:
            raise ValueError(
                "runtime_pos_candidates must contain exactly one row per Scriptorium word token"
            )
        if resolved:
            digest.update(b",")
        resolved.extend(resolve_runtime_pos(row) for row in batch)
        encoded = json.dumps(batch, ensure_ascii=False, separators=(",", ":"))
        digest.update(encoded[1:-1].encode("utf-8"))
    if len(resolved) != expected_count:
        raise ValueError(
            "runtime_pos_candidates must contain exactly one row per Scriptorium word token"
        )
    digest.update(b"]")
    return resolved, digest.hexdigest()


def analyze_pos_metrics(
    text: str,
    runtime_pos_candidates: Iterable[Iterable[str]],
    *,
    runtime_profile: str,
) -> dict[str, object]:
    """Build one ``scriptorium-pos-metrics-v1`` artifact.

    ``runtime_pos_candidates`` contains exactly one runtime-analysis sequence per
    ``scriptorium-text-v1`` word token. The aggregation layer stays provider-neutral;
    a future native adapter may supply pinned pylem values without changing these
    metric formulas.
    """
    if not isinstance(runtime_profile, str) or not runtime_profile.strip():
        raise ValueError("runtime_profile must be a non-empty string")

    normalized = normalize_text(text)
    words = word_tokens(normalized)
    sentences = sentence_spans(normalized)
    resolved, runtime_digest = _resolve_runtime_candidates(runtime_pos_candidates, len(words))
    bigram_counts, position_counts = _sequence_counts(words, sentences, resolved)
    word_count = len(words)
    sentence_count = len(sentences)
    defined_count = sum(bucket is not None for bucket in resolved)
    undefined_count = word_count - defined_count
    bucket_counts = Counter(bucket for bucket in resolved if bucket is not None)

    buckets = {
        bucket: {
            "count": bucket_counts[bucket],
            "percent_of_defined": _percent(bucket_counts[bucket], defined_count),
        }
        for bucket in FANTLAB_POS_BUCKETS
    }

    bigrams = {
        first: {
            second: {
                "raw_count": bigram_counts[(first, second)],
                "per_1000_words": _per_1000(bigram_counts[(first, second)], word_count),
            }
            for second in FANTLAB_POS_BUCKETS
        }
        for first in FANTLAB_POS_BUCKETS
    }

    positions: dict[str, dict[str, dict[str, int | float | None]]] = {}
    for position in range(1, MAX_POSITION + 1):
        counts = position_counts[position - 1]
        positions[str(position)] = {
            bucket: {
                "raw_count": counts[bucket],
                "percent": _percent(counts[bucket], sentence_count),
            }
            for bucket in FANTLAB_POS_BUCKETS
        }

    return {
        "schema_version": POS_SCHEMA_VERSION,
        "metric_contract_id": "fantlab-2022-v1",
        "profile": POS_PROFILE,
        "text_profile": NORMALIZATION_PROFILE,
        "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
        "mapping_contract": POS_MAPPING_CONTRACT,
        "runtime_profile": runtime_profile.strip(),
        "runtime_analysis_sha256": runtime_digest,
        "compatibility_status": "inferred",
        "input": {
            "word_count": word_count,
            "sentence_count": sentence_count,
        },
        "metrics": {
            "undefined": {
                "count": undefined_count,
                "percent_of_words": _percent(undefined_count, word_count),
            },
            "defined": {
                "count": defined_count,
                "percent_of_words": _percent(defined_count, word_count),
            },
            "service_words": {
                "count": None,
                "percent_of_defined": None,
                "status": "unresolved",
                "reason": "FantLab's exact POS-to-service aggregation is not established.",
            },
            "buckets": buckets,
            "bigrams": bigrams,
            "positions": positions,
        },
    }


def _iter_aligned_buckets(words, sentences, resolved):
    """Yield the sentence index and POS slot for each aligned word."""
    sentence_index = 0
    for token, bucket in zip(words, resolved):
        while sentence_index < len(sentences) and token.start >= sentences[sentence_index].end:
            sentence_index += 1
        if sentence_index >= len(sentences):
            raise ValueError("word token is not covered by a sentence candidate")
        sentence = sentences[sentence_index]
        if token.start < sentence.start or token.end > sentence.end:
            raise ValueError("word token crosses a sentence candidate boundary")
        yield sentence_index, bucket


def _sentence_bucket_rows(words, sentences, resolved):
    rows: list[list[str | None]] = [[] for _ in sentences]
    for sentence_index, bucket in _iter_aligned_buckets(words, sentences, resolved):
        rows[sentence_index].append(bucket)
    return tuple(tuple(row) for row in rows)


def _sequence_counts(words, sentences, resolved):
    """Aggregate adjacent pairs and the first 20 positions without a sentence matrix."""
    bigrams: Counter[tuple[str, str]] = Counter()
    positions: list[Counter[str]] = [Counter() for _ in range(MAX_POSITION)]
    previous_sentence = -1
    previous_bucket = None
    position = 0
    for sentence_index, bucket in _iter_aligned_buckets(words, sentences, resolved):
        if sentence_index != previous_sentence:
            previous_sentence = sentence_index
            previous_bucket = None
            position = 0
        if bucket is not None:
            if previous_bucket is not None:
                bigrams[(previous_bucket, bucket)] += 1
            if position < MAX_POSITION:
                positions[position][bucket] += 1
        previous_bucket = bucket
        position += 1
    return bigrams, positions


def _percent(part: int, whole: int) -> float | None:
    if whole == 0:
        return None
    return part * 100.0 / whole


def _per_1000(count: int, word_count: int) -> float | None:
    if word_count == 0:
        return None
    return count * 1000.0 / word_count
