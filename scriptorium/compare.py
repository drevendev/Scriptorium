"""Strict, local-only comparison of two Scriptorium Reader analysis JSON files.

Numbers are compared as exact JSON decimals. This is not a FantLab parity test.
"""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation, localcontext
from html import escape
import io
import json
import math
from pathlib import Path
import re

from .analyze import (
    LOCAL_ANALYSIS_SCHEMA, MAX_ANALYSIS_BYTES, MAX_DICTIONARY_BYTES, REPRESENTATIVE_CHARACTERS,
    LocalInputError, build_local_analysis, _markdown_text, _read_bounded_regular_file, _write_new,
)
from .csv_safety import safe_csv_text, write_csv_stdout
from .epub import EpubError, MAX_ARCHIVE_BYTES, extract_epub
from .metric_labels import METRIC_LABELS
from .metrics import analyze_deterministic_metrics

SCHEMA = "scriptorium-private-comparison-v1"
MAX_REPORT_BYTES = 8 * 1024 * 1024
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_DICTIONARY_METRICS = frozenset((
    "fantlab.vocabulary.active_dictionary", "fantlab.vocabulary.active_nondictionary",
    "fantlab.vocabulary.uasz_3000", "fantlab.vocabulary.uasz_10000",
    "fantlab.vocabulary.uasz_100000",
))


class CompareError(ValueError):
    """A controlled, path-private problem with local derived evidence."""


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise CompareError("duplicate JSON object key")
        result[key] = value
    return result


def _decimal_token(token: str) -> Decimal:
    # Do not expand unreasonable scientific exponents or unbounded digit strings.
    if len(token) > 72:
        raise CompareError("numeric literal exceeds comparison bounds")
    try:
        value = Decimal(token)
    except InvalidOperation as exc:
        raise CompareError("invalid numeric literal") from exc
    if not value.is_finite() or abs(value.as_tuple().exponent) > 40:
        raise CompareError("numeric literal exceeds comparison bounds")
    return value


def _integer_token(token: str) -> int:
    if len(token) > 16:
        raise CompareError("integer literal exceeds comparison bounds")
    return int(token)


def _reject_constant(_: str):
    raise CompareError("nonfinite numeric literal")


def load_report(path: Path) -> dict[str, object]:
    raw = _read_bounded_regular_file(path, MAX_REPORT_BYTES, "analysis JSON")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                            parse_int=_integer_token, parse_float=_decimal_token,
                            parse_constant=_reject_constant)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise CompareError("invalid or unsupported analysis JSON") from exc
    validate_report(result)
    return result


def _obj(value: object, keys: set[str], label: str) -> dict[str, object]:
    if type(value) is not dict or set(value) != keys:
        raise CompareError(f"invalid {label} contract")
    return value


def _text(value: object, label: str, max_length: int = 160) -> str:
    if type(value) is not str or not value.strip() or len(value) > max_length:
        raise CompareError(f"invalid {label} identity")
    return value


def _sha(value: object, label: str) -> str:
    if type(value) is not str or _HEX.fullmatch(value) is None:
        raise CompareError(f"invalid {label} digest")
    return value


def _nonnegative_int(value: object, label: str, limit: int = 1_000_000_000) -> int:
    if type(value) is not int or not 0 <= value <= limit:
        raise CompareError(f"invalid {label} count")
    return value


def _number(value: object, label: str) -> Decimal | None:
    if value is None:
        return None
    if type(value) is int:
        _nonnegative_int(value, label)
        return Decimal(value)
    if type(value) is float:
        if not math.isfinite(value):
            raise CompareError(f"invalid {label} numeric value")
        value = Decimal(repr(value))
    if type(value) is not Decimal or not value.is_finite():
        raise CompareError(f"invalid {label} numeric value")
    if value < 0 or value.adjusted() > 12 or value.adjusted() < -40:
        raise CompareError(f"invalid {label} numeric domain")
    return value


def _snapshot() -> dict[str, object]:
    # The actual analyzer owns the 29-ID unit/evidence registry, not this viewer.
    return analyze_deterministic_metrics("")


def validate_report(report: object) -> None:
    doc = _obj(report, {"schema_version", "metric_contract_id", "source", "analyzer",
                        "representativeness", "metrics"}, "top-level")
    canonical = _snapshot()
    if doc["schema_version"] != LOCAL_ANALYSIS_SCHEMA or doc["metric_contract_id"] != canonical["metric_contract_id"]:
        raise CompareError("unsupported local-analysis metric contract")

    source = _obj(doc["source"], {"raw_sha256", "byte_count", "normalized_sha256",
                                  "normalized_character_count", "source_text_embedded"}, "source")
    if source["source_text_embedded"] is not False:
        raise CompareError("source text must not be embedded")
    _sha(source["raw_sha256"], "raw source")
    _sha(source["normalized_sha256"], "normalized source")
    byte_count = _nonnegative_int(source["byte_count"], "source bytes", MAX_ANALYSIS_BYTES)
    length = _nonnegative_int(source["normalized_character_count"], "normalized characters", MAX_ANALYSIS_BYTES)
    if length > byte_count:
        raise CompareError("inconsistent source size")

    analyzer = _obj(doc["analyzer"], {"scriptorium_revision", "profiles", "dependencies"}, "analyzer")
    if analyzer["scriptorium_revision"] is not None:
        _text(analyzer["scriptorium_revision"], "revision")
    profiles = _obj(analyzer["profiles"], set(canonical["profiles"]), "analyzer profiles")
    for key, value in profiles.items():
        _text(value, f"{key} profile")
    dependencies = _obj(analyzer["dependencies"], {"vocabulary_dictionary"}, "dependencies")
    dictionary = dependencies["vocabulary_dictionary"]
    if dictionary is not None:
        dictionary = _obj(dictionary, {"profile", "normalized_lexemes_sha256", "lexeme_count"}, "dictionary")
        _text(dictionary["profile"], "dictionary profile")
        _sha(dictionary["normalized_lexemes_sha256"], "dictionary")
        _nonnegative_int(dictionary["lexeme_count"], "dictionary lexemes")

    representative = _obj(doc["representativeness"], {"calibration_threshold_characters",
                         "meets_calibration_threshold", "note"}, "representativeness")
    if representative["calibration_threshold_characters"] != REPRESENTATIVE_CHARACTERS or type(representative["meets_calibration_threshold"]) is not bool or representative["meets_calibration_threshold"] != (length >= REPRESENTATIVE_CHARACTERS):
        raise CompareError("invalid representativeness status")
    _text(representative["note"], "representativeness note", 1000)

    rows = _obj(doc["metrics"], set(METRIC_LABELS), "29-metric collection")
    baseline = canonical["metrics"]
    if set(baseline) != set(METRIC_LABELS):
        raise CompareError("local metric registry drift")
    for metric_id, standard in baseline.items():
        row = _obj(rows[metric_id], set(standard), "metric row")
        for name in ("unit", "compatibility_status", "definition_evidence"):
            if row[name] != standard[name]:
                raise CompareError("metric unit or evidence contract mismatch")
        value = _number(row["value"], "metric")
        if value is not None:
            if (standard["unit"] == "percent" and value > 100) or (standard["unit"] in ("characters", "words", "sentences") and type(row["value"]) is not int):
                raise CompareError("invalid metric value domain")
        if "raw_count" in row:
            _nonnegative_int(row["raw_count"], "punctuation raw count")
    if rows["fantlab.general.characters"]["value"] != length:
        raise CompareError("character metric contradicts source identity")
    # These measures are emitted unconditionally as exact counts by the
    # canonical deterministic engine.  Treating an imported null as an
    # unavailable *rate* is valid, but treating an obligatory count as null
    # used to reach comparisons below and raise an uncontrolled TypeError.
    required_counts = (
        "fantlab.general.words",
        "scriptorium.general.sentences",
        "fantlab.vocabulary.unique_words",
    )
    for metric_id in required_counts:
        _nonnegative_int(rows[metric_id]["value"], metric_id)
    words = rows["fantlab.general.words"]["value"]
    sentences = rows["scriptorium.general.sentences"]["value"]
    unique = rows["fantlab.vocabulary.unique_words"]["value"]
    if words > length or unique > words or sentences > length:
        raise CompareError("inconsistent source/word/sentence statistics")
    current_vocabulary = all(profiles[key] == canonical["profiles"][key]
                             for key in ("normalization", "metrics", "vocabulary"))
    if current_vocabulary and (unique == 0) != (words == 0):
        raise CompareError("distinct-word presence contradicts word count")
    # The canonical deterministic engine computes these means from nonempty,
    # non-overlapping word/sentence spans. An imported null with a positive
    # denominator, or an impossible character budget, is not an unavailable
    # metric: it is a contradictory derived report. Allow one source character
    # of headroom for binary64 division rounding on very large manuscripts.
    for metric_id, denominator in (
        ("fantlab.general.mean_word_length_chars", words),
        ("fantlab.general.mean_sentence_length_chars", sentences),
    ):
        mean = _number(rows[metric_id]["value"], metric_id)
        if denominator == 0:
            if mean is not None:
                raise CompareError("mean exists without its denominator")
        elif (mean is None or mean < 1
              or mean * Decimal(denominator) > Decimal(length + 1)):
            raise CompareError("mean contradicts word/sentence source budget")
    # Dialogue-v1 partitions all nonblank paragraphs into narration/dialogue.
    # Its non-whitespace denominator is empty exactly when text-v1 emits no
    # sentence spans. A positive share requires at least one dialogue sentence
    # and a defined author-remark rate (including genuine zero).
    # Do not apply these inferred relationships to unknown future profiles.
    if all(profiles[key] == canonical["profiles"][key]
           for key in ("normalization", "metrics", "dialogue")):
        def dialogue_value(name):
            return _number(rows["fantlab.dialogue." + name]["value"], name)

        share = dialogue_value("share_percent")
        remarks = dialogue_value("author_text_inside_dialogue_percent")
        dialogue_mean = dialogue_value("mean_dialogue_sentence_length_chars")
        narration_mean = dialogue_value("mean_narration_sentence_length_chars")
        if (share is None) != (sentences == 0):
            raise CompareError("dialogue share contradicts sentence presence")
        has_dialogue = share is not None and share > 0
        has_narration = share is not None and share < 100
        if (remarks is not None) != has_dialogue:
            raise CompareError("author-remark rate contradicts dialogue presence")
        for mean, present in ((dialogue_mean, has_dialogue), (narration_mean, has_narration)):
            if (mean is not None) != present or (mean is not None and not 1 <= mean <= length):
                raise CompareError("dialogue or narration mean contradicts source coverage")

    # Punctuation rates are exact deterministic derivatives of the same
    # exported raw event counts and word denominator (metrics-v4).  A valid
    # JSON schema/hash declaration alone does not prove this relationship.
    # Recompute the same binary64 expression used by metrics._per_1000 and
    # compare its shortest round-trip decimal, not an ad-hoc tolerance.
    punctuation_events = 0
    for metric_id, row in rows.items():
        if not metric_id.startswith("fantlab.punctuation."):
            continue
        raw_count = row["raw_count"]
        punctuation_events += raw_count
        if raw_count > length:
            raise CompareError("punctuation count exceeds normalized source")
        expected = None if words == 0 else Decimal(repr(raw_count * 1000.0 / words))
        if _number(row["value"], metric_id) != expected:
            raise CompareError("punctuation rate contradicts raw count or word denominator")

    # Each metrics-v4 word token occupies at least one normalized character.
    # Punctuation-v2 greedily consumes disjoint glyph spans and excludes
    # lexical hyphens inside word tokens. Thus each punctuation event must
    # occupy at least one *other* character. A report may provide individually
    # plausible counts and exactly recomputed rates while claiming more events
    # than its declared normalized text can contain.
    if words + punctuation_events > length:
        raise CompareError("word and punctuation event totals exceed normalized source")

    # A compound event can require more than one character even when its
    # raw_count and derived rate are both internally consistent. For the
    # current greedy scanner, ?…/!… and ?! require at least two characters,
    # and !!! requires three. Ellipsis alone can be one character (U+2026).
    # Do not impose these version-specific widths on unknown future profiles.
    if all(profiles[key] == canonical["profiles"][key]
           for key in ("normalization", "metrics", "punctuation")):
        extra_characters = sum(
            rows[f"fantlab.punctuation.{key}.per_1000_words"]["raw_count"] * extra
            for key, extra in (
                ("question_ellipsis", 1),
                ("exclamation_ellipsis", 1),
                ("triple_exclamation", 2),
                ("question_exclamation", 1),
            )
        )
        if words + punctuation_events + extra_characters > length:
            raise CompareError("compound punctuation exceeds normalized character budget")

    if dictionary is None:
        if any(rows[mid]["value"] is not None for mid in _DICTIONARY_METRICS):
            raise CompareError("dictionary-dependent value without dictionary")
    else:
        active_dictionary = _nonnegative_int(
            rows["fantlab.vocabulary.active_dictionary"]["value"], "active dictionary"
        )
        active_nondictionary = _nonnegative_int(
            rows["fantlab.vocabulary.active_nondictionary"]["value"], "active nondictionary"
        )
        if active_dictionary > dictionary["lexeme_count"] or active_dictionary + active_nondictionary != unique:
            raise CompareError("dictionary partition contradicts distinct-word counts")
        for window_size in (3000, 10000, 100000):
            metric_id = f"fantlab.vocabulary.uasz_{window_size}"
            derived = _number(rows[metric_id]["value"], metric_id)
            if (derived is None) != (words < window_size):
                raise CompareError("dictionary diversity window contradicts word count")
            # A rolling window only contains lexemes already present somewhere
            # in this same document. Its distinct dictionary-word average
            # cannot exceed the globally observed active dictionary vocabulary,
            # even when the supplied dictionary itself is much larger.
            if derived is not None and derived > min(window_size, active_dictionary):
                raise CompareError("dictionary diversity exceeds active vocabulary")
            if current_vocabulary and derived is not None:
                # Complete step-1 windows cover every token. If any dictionary
                # lexeme occurs, at least one window contains it. A sole
                # complete window contains the entire observed vocabulary.
                if (derived == 0) != (active_dictionary == 0):
                    raise CompareError("dictionary window contradicts vocabulary presence")
                if words == window_size and derived != active_dictionary:
                    raise CompareError("single dictionary window contradicts active vocabulary")


def _digest_metadata(report: dict[str, object]) -> dict[str, object]:
    source, analyzer = report["source"], report["analyzer"]
    return {
        "raw_sha256": source["raw_sha256"],
        "normalized_sha256": source["normalized_sha256"],
        "bytes": source["byte_count"],
        "normalized_characters": source["normalized_character_count"],
        "meets_calibration_threshold": report["representativeness"]["meets_calibration_threshold"],
        "scriptorium_revision": analyzer["scriptorium_revision"],
        "profiles": dict(analyzer["profiles"]),
        "dictionary": None if analyzer["dependencies"]["vocabulary_dictionary"] is None else dict(analyzer["dependencies"]["vocabulary_dictionary"]),
    }


def _decimal_string(value: object) -> str | None:
    number = _number(value, "metric")
    return None if number is None else str(number)


def _exact_difference(left: Decimal, right: Decimal) -> str:
    """Subtract accepted decimal observations without context-precision rounding.

    JSON admits up to 72-character decimal literals and exponents up to 40.
    The Python Decimal default 28-digit context can silently round their
    difference. Derive sufficient precision from the two exact operands;
    the result is still a decimal string, never converted through float.
    """
    lowest_exponent = min(left.as_tuple().exponent, right.as_tuple().exponent)
    highest_adjusted = max(left.adjusted(), right.adjusted())
    required_digits = max(1, highest_adjusted - lowest_exponent + 1)
    with localcontext() as ctx:
        ctx.prec = max(28, required_digits)
        return str(right - left)


def _validate_cross_report_identity(left: dict[str, object], right: dict[str, object]) -> None:
    """Reject contradictions provable from digest and version identities alone.

    The reports are unauthenticated declarations; these checks do *not* prove
    either digest is truthful. They prevent an imported pair from asserting
    contradictory lengths/normalizations or deterministic values for the
    same declared normalized bytes and exact algorithm/dependency identity.
    """
    a_source, b_source = left["source"], right["source"]
    a_engine, b_engine = left["analyzer"], right["analyzer"]
    same_raw = a_source["raw_sha256"] == b_source["raw_sha256"]
    same_normalized = a_source["normalized_sha256"] == b_source["normalized_sha256"]
    if same_raw:
        if a_source["byte_count"] != b_source["byte_count"]:
            raise CompareError("same raw digest has inconsistent byte counts")
        if (a_engine["profiles"]["normalization"] == b_engine["profiles"]["normalization"]
                and not same_normalized):
            raise CompareError("same raw digest and normalization profile have different normalized digests")
    if same_normalized and a_source["normalized_character_count"] != b_source["normalized_character_count"]:
        raise CompareError("same normalized digest has inconsistent character counts")
    # Declared algorithm profiles and dictionary content determine method
    # identity.  A changed commit/revision label alone is not a declared new
    # metric algorithm: the same normalized input must still be deterministic.
    # Otherwise the comparison would silently report a nonzero difference for
    # one text despite claiming its two declared measurement methods match.
    if same_normalized and a_engine["profiles"] == b_engine["profiles"]:
        # Dictionary identity is a dependency of only five vocabulary metrics.
        # Changing it must not excuse drift in word, sentence, punctuation or
        # dialogue values for the very same normalized bytes and algorithm.
        dictionary_equal = a_engine["dependencies"] == b_engine["dependencies"]
        for metric_id in METRIC_LABELS:
            if metric_id in _DICTIONARY_METRICS and not dictionary_equal:
                continue
            a_row, b_row = left["metrics"][metric_id], right["metrics"][metric_id]
            if (_number(a_row["value"], metric_id) != _number(b_row["value"], metric_id)
                    or a_row.get("raw_count") != b_row.get("raw_count")):
                raise CompareError("same normalized input and method have contradictory measurements")


def build_comparison(left: dict[str, object], right: dict[str, object]) -> dict[str, object]:
    validate_report(left)
    validate_report(right)
    _validate_cross_report_identity(left, right)
    rows = []
    profiles_equal = left["analyzer"]["profiles"] == right["analyzer"]["profiles"]
    dictionaries_equal = left["analyzer"]["dependencies"] == right["analyzer"]["dependencies"]
    canonical_rows = _snapshot()["metrics"]
    for metric_id in sorted(METRIC_LABELS):
        unit = canonical_rows[metric_id]["unit"]
        a, b = left["metrics"][metric_id]["value"], right["metrics"][metric_id]["value"]
        a_value, b_value = _number(a, "metric"), _number(b, "metric")
        if not profiles_equal:
            status, reason = "incomparable", "Algorithm profiles differ"
        elif metric_id in _DICTIONARY_METRICS and not dictionaries_equal:
            status, reason = "incomparable", "Dictionary identities differ"
        elif a_value is None or b_value is None:
            status, reason = "unavailable", "At least one measurement is not run or undefined"
        else:
            status, reason = "comparable", "Both derived values use the same declared method"
        rows.append({
            "metric_id": metric_id,
            "label": METRIC_LABELS[metric_id],
            "unit": unit,
            "definition_evidence": canonical_rows[metric_id]["definition_evidence"],
            "compatibility_status": canonical_rows[metric_id]["compatibility_status"],
            "left": _decimal_string(a),
            "right": _decimal_string(b),
            "difference": _exact_difference(a_value, b_value) if status == "comparable" else None,
            "difference_unit": "percentage_points" if status == "comparable" and unit == "percent" else unit if status == "comparable" else None,
            "comparison_status": status,
            "reason": reason,
        })
    return {
        "schema_version": SCHEMA,
        "metric_contract_id": left["metric_contract_id"],
        "direction": "right_minus_left",
        "scientific_boundary": "Inferred/extension local measurements only; not verified FantLab parity (M2 0/5).",
        "left_source": _digest_metadata(left),
        "right_source": _digest_metadata(right),
        "metrics": rows,
    }


def render_json(comparison: dict[str, object]) -> str:
    return json.dumps(comparison, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def render_csv(comparison: dict[str, object]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    fields = ("metric_id", "label", "unit", "compatibility_status", "definition_evidence",
              "left", "right", "difference", "difference_unit", "comparison_status", "reason",
              "left_sha256", "right_sha256")
    writer.writerow(fields)
    for row in comparison["metrics"]:
        values = [row.get(k) for k in fields[:11]] + [comparison["left_source"]["raw_sha256"], comparison["right_source"]["raw_sha256"]]
        writer.writerow([("" if v is None else str(v) if index in (5, 6, 7) else safe_csv_text(str(v)))
                         for index, v in enumerate(values)])
    return out.getvalue()



def _interpretation_notes(comparison: dict[str, object]) -> list[str]:
    """Source-free context for descriptive deltas, not statistical inference."""
    lengths = []
    for side in ("left_source", "right_source"):
        source = comparison.get(side)
        if type(source) is not dict:
            raise CompareError("missing comparison provenance")
        length = source.get("normalized_characters")
        if type(length) is not int or not 0 <= length <= MAX_ANALYSIS_BYTES:
            raise CompareError("invalid comparison source length")
        if source.get("meets_calibration_threshold") is not (length >= REPRESENTATIVE_CHARACTERS):
            raise CompareError("invalid comparison calibration status")
        lengths.append(length)
    shortest, longest = sorted(lengths)
    notes = [
        "Raw word, character and sentence counts depend on input length; use rates for "
        "descriptive style comparisons. Neither deltas nor rates demonstrate causation."
    ]
    if shortest < REPRESENTATIVE_CHARACTERS:
        notes.append(
            "At least one input is below the 300,000-character calibration floor "
            "(including spaces). These measurements may not represent an author's broader style."
        )
    if shortest == 0:
        notes.append("At least one input is empty; some rates and differences are unavailable.")
    elif longest >= shortest * 2:
        notes.append(
            "The longer input contains at least twice as many normalized characters as "
            "the shorter one. Absolute-count differences are especially length-sensitive."
        )
    return notes


def render_markdown(comparison: dict[str, object], *, title: str = "Two private analyses") -> str:
    """Portable source-free Markdown for two validated Reader analyses.

    build_comparison() validates the inputs first. Presentation gates also
    reject a caller-supplied false parity claim or altered metric registry.
    """
    boundary = "Inferred/extension local measurements only; not verified FantLab parity (M2 0/5)."
    if (type(comparison) is not dict
            or comparison.get("schema_version") != SCHEMA
            or comparison.get("direction") != "right_minus_left"
            or comparison.get("scientific_boundary") != boundary):
        raise CompareError("unsupported private comparison contract")
    rows = comparison.get("metrics")
    if type(rows) is not list or len(rows) != len(METRIC_LABELS):
        raise CompareError("private comparison requires 29 metrics")
    baseline = _snapshot()
    canonical = baseline["metrics"]

    def value(item: object, *, missing: str = "Unavailable") -> str:
        return missing if item is None else _markdown_text(item)

    left = comparison.get("left_source")
    right = comparison.get("right_source")
    if type(left) is not dict or type(right) is not dict:
        raise CompareError("missing comparison provenance")
    lines = [
        "# " + _markdown_text(title),
        "",
        "> **Scientific status:** " + _markdown_text(boundary),
        "> Imported JSON values and hashes are unauthenticated declarations.",
        "> No manuscript text is embedded or uploaded.",
        "",
        "**Difference:** right minus left. Percentage differences are percentage",
        "points, not relative percentage changes. Unknown is not zero.",
        "Incompatible methods have no numeric difference.",
        "Compatibility and definition evidence classify the method, not FantLab parity.",
        "",
        "## Interpretation notes",
        "",
        *["- " + _markdown_text(note) for note in _interpretation_notes(comparison)],
        "",
        "## Source and method provenance",
        "",
        "| Field | Left report | Right report |",
        "| :-- | :-- | :-- |",
    ]
    fields = (
        ("Raw SHA-256", "raw_sha256"),
        ("Normalized SHA-256", "normalized_sha256"),
        ("Input bytes", "bytes"),
        ("Normalized characters (including spaces)", "normalized_characters"),
        ("Meets 300,000-character calibration floor", "meets_calibration_threshold"),
        ("Scriptorium revision", "scriptorium_revision"),
    )
    for label, key in fields:
        if key not in left or key not in right:
            raise CompareError("missing comparison source metadata")
        lines.append("| " + label + " | " + value(left[key], missing="not recorded") +
                     " | " + value(right[key], missing="not recorded") + " |")
    for key in sorted(baseline["profiles"]):
        for source in (left, right):
            if type(source.get("profiles")) is not dict or key not in source["profiles"]:
                raise CompareError("missing comparison algorithm profile")
        lines.append("| " + _markdown_text(key) + " profile | " +
                     value(left["profiles"][key]) + " | " + value(right["profiles"][key]) + " |")
    lines.append("| Dictionary identity | " +
                 value(json.dumps(left.get("dictionary"), ensure_ascii=False, sort_keys=True)) +
                 " | " +
                 value(json.dumps(right.get("dictionary"), ensure_ascii=False, sort_keys=True)) +
                 " |")
    lines.extend([
        "",
        "## All 29 metric fields (including unavailable)",
        "",
        "| Metric | Metric ID | Left | Right | Difference | Unit | Difference unit | Status | Reason | Compatibility | Definition evidence |",
        "| :-- | :-- | --: | --: | --: | :-- | :-- | :-- | :-- | :-- | :-- |",
    ])
    seen = set()
    for row in rows:
        if type(row) is not dict:
            raise CompareError("invalid comparison metric row")
        metric_id = row.get("metric_id")
        if (type(metric_id) is not str or metric_id not in canonical or metric_id in seen
                or row.get("label") != METRIC_LABELS[metric_id]
                or row.get("unit") != canonical[metric_id]["unit"]
                or row.get("compatibility_status") != canonical[metric_id]["compatibility_status"]
                or row.get("definition_evidence") != canonical[metric_id]["definition_evidence"]):
            raise CompareError("invalid comparison metric identity")
        seen.add(metric_id)
        status = row.get("comparison_status")
        if status not in ("comparable", "unavailable", "incomparable"):
            raise CompareError("invalid comparison metric status")
        if (status == "comparable") != (row.get("difference") is not None):
            raise CompareError("inconsistent comparison delta")
        difference = value(row.get("difference"),
                           missing="Not comparable" if status == "incomparable" else "Unavailable")
        cells = (
            row["label"], metric_id, value(row.get("left")), value(row.get("right")),
            difference, row["unit"], value(row.get("difference_unit")),
            status, value(row.get("reason")), row["compatibility_status"], row["definition_evidence"],
        )
        lines.append("| " + " | ".join(_markdown_text(cell) if index in (0, 1, 5, 7, 9, 10)
                     else cell for index, cell in enumerate(cells)) + " |")
    if seen != set(METRIC_LABELS):
        raise CompareError("incomplete comparison metric registry")
    return "\n".join(lines).rstrip() + "\n"



def _render_punctuation_pair_chart(comparison: dict[str, object]) -> str:
    """Compare 14 source-backed punctuation rates on one shared visual scale.

    Only rows explicitly marked comparable receive paired bars. All exact
    measurements and signed differences remain in the complete table below.
    """
    rows = [
        row for row in comparison["metrics"]
        if row["metric_id"].startswith("fantlab.punctuation.")
    ]
    if len(rows) != 14 or len({row["metric_id"] for row in rows}) != 14:
        raise CompareError("incomplete punctuation comparison")

    observed: list[tuple[dict[str, object], Decimal, Decimal]] = []
    for row in rows:
        if row["comparison_status"] != "comparable":
            continue
        if row["left"] is None or row["right"] is None:
            raise CompareError("missing comparable punctuation rate")
        left, right = (_decimal_token(str(row[side])) for side in ("left", "right"))
        if left < 0 or right < 0:
            raise CompareError("negative punctuation rate")
        observed.append((row, left, right))
    maximum = max((rate for _, a, b in observed for rate in (a, b)), default=Decimal(0))
    by_id = {row["metric_id"]: (a, b) for row, a, b in observed}

    def side_bar(side: str, rate: Decimal, exact: str) -> str:
        width = rate / maximum * 100 if maximum else Decimal(0)
        nonzero = ' data-nonzero="true"' if rate > 0 else ""
        return (
            f'<div class="pair-side"><span class="pair-track" aria-hidden="true">'
            f'<span class="pair-fill pair-{side}"{nonzero} style="width: {width:.2f}%"></span>'
            f'</span><span class="pair-value">{side.capitalize()}: '
            f'{escape(exact)} occurrences / 1,000 words</span></div>'
        )

    items = []
    for row in rows:
        mid = row["metric_id"]
        label = escape(row["label"])
        status = row["comparison_status"]
        if status == "comparable":
            a, b = by_id[mid]
            body = (
                '<div class="pair-sides">'
                + side_bar("left", a, row["left"]) + side_bar("right", b, row["right"])
                + '</div><p class="pair-difference">Right minus left: '
                + escape(row["difference"]) + ' occurrences / 1,000 words</p>'
            )
        elif status == "incomparable":
            body = '<p class="pair-unavailable">Incomparable methods — no paired bars.</p>'
        elif status == "unavailable":
            body = '<p class="pair-unavailable">Unavailable — at least one rate is not run; not zero.</p>'
        else:
            raise CompareError("invalid punctuation comparison status")
        items.append(
            f'<li class="punctuation-pair" data-metric-id="{escape(mid, quote=True)}">'
            f'<h3>{label}</h3>{body}</li>'
        )
    empty = (
        '<p role="status">No comparable punctuation rates. Unknown is not zero.</p>'
        if not observed else ""
    )
    return (
        '<section class="punctuation-comparison" aria-labelledby="punctuation-compare-heading">'
        '<h2 id="punctuation-compare-heading">Punctuation profiles</h2>'
        '<p>Two measured rates per 1,000 words on one shared scale: the longest '
        'bar is the highest available comparable rate across both reports, '
        '<strong>not</strong> a percent of the text or a FantLab score. '
        'A visible tick marks tiny nonzero values. Exact right-minus-left '
        'differences, units and all 29 measurements remain in the table.</p>'
        + empty + '<ol class="punctuation-pairs">' + "".join(items) + '</ol></section>'
    )


def render_html(comparison: dict[str, object], *, title: str = "Two private analyses") -> str:
    # Enforce the same 29-field identity/status contract used by Markdown.
    render_markdown(comparison, title=title)
    punctuation_html = _render_punctuation_pair_chart(comparison)
    notes_html = "".join("<li>" + escape(note) + "</li>" for note in _interpretation_notes(comparison))
    name = escape(title)
    rows = []
    for row in comparison["metrics"]:
        def cell(key: str) -> str:
            value = row[key]
            return escape(str(value)) if value is not None else "Not available"
        rows.append(
            "<tr><th scope='row'>" + escape(row["label"]) + "<small><code>" + escape(row["metric_id"]) +
            "</code></small></th><td>" + cell("left") + "</td><td>" + cell("right") +
            "</td><td>" + cell("unit") + "</td><td>" + cell("difference") + "</td><td>" + cell("difference_unit") +
            "</td><td>" + cell("comparison_status") + "<small>" + cell("reason") + "</small></td>" +
            "<td>" + cell("compatibility_status") + "</td><td>" + cell("definition_evidence") + "</td></tr>"
        )
    def source_card(label: str, source: dict[str, object]) -> str:
        return ("<article class='card'><h2>" + escape(label) + "</h2><p><strong>Normalized characters:</strong> " +
                str(source["normalized_characters"]) + "</p><p><strong>Source SHA-256:</strong> <code>" +
                escape(source["raw_sha256"]) + "</code></p><details><summary>Reproducibility details</summary>" +
                "<p>Normalized SHA-256: <code>" + escape(source["normalized_sha256"]) + "</code></p>" +
                "<p>Declared revision: <code>" + escape(str(source["scriptorium_revision"] or "not recorded")) + "</code></p>" +
                "<p>Dictionary identity: <code>" + escape(json.dumps(source["dictionary"], ensure_ascii=False, sort_keys=True)) + "</code></p>" +
                "<p>Length meets calibration floor: " + str(source["meets_calibration_threshold"]) + "</p>" +
                "<dl>" + "".join("<dt>" + escape(k) + "</dt><dd>" + escape(v) + "</dd>"
                for k, v in sorted(source["profiles"].items())) + "</dl></details></article>")
    css = """*{box-sizing:border-box}body{margin:0;background:#f7f3ea;color:#243b34;font:16px/1.6 system-ui,sans-serif}
main{max-width:75rem;margin:auto;padding:clamp(1rem,4vw,3rem)}h1,h2{font-family:Georgia,serif;line-height:1.16}
h1{font-size:clamp(2.2rem,5vw,4rem)}.eyebrow{font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#23615b}
.lead{max-width:69ch;font-size:1.12rem}.notice{background:#e3ece7;padding:1rem 1.25rem;border-left:4px solid #35766e}
.interpretation{border:1px solid #b9c5b9;border-radius:.6rem;padding:1rem 1.5rem;margin:1.5rem 0;background:#fffdfa}.interpretation h2{margin:.2rem 0}.interpretation li+li{margin-top:.4rem}
.cards{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;margin:2rem 0}.card{background:#fffdfa;padding:1.25rem;border:1px solid #d8d0c0;border-radius:.6rem;min-width:0}
code{overflow-wrap:anywhere}.scroll{overflow:auto;border:1px solid #d8d0c0;background:#fffdfa;border-radius:.5rem}
table{border-collapse:collapse;width:100%;min-width:50rem;font-variant-numeric:tabular-nums}th,td{text-align:left;border-bottom:1px solid #d8d0c0;padding:.75rem;vertical-align:top}caption{text-align:left;padding:1rem;font-weight:600}
small{display:block;font-size:.75rem;font-weight:400;color:#4f635a}details summary{cursor:pointer;padding:.75rem 0;min-height:44px}
.skip{position:absolute;left:-9999px}.skip:focus{left:1rem;top:1rem;background:white;padding:1rem}
:focus-visible{outline:3px solid #a15b1e;outline-offset:3px}
.punctuation-comparison{margin:1.8rem 0 2.5rem;padding-block:1.25rem;border-block:1px solid #b9c5b9}
.punctuation-comparison>p{max-width:76ch}.punctuation-pairs{padding:0;list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr));gap:.8rem}
.punctuation-pair{min-width:0;padding:1rem;background:#fffdfa;border:1px solid #d8d0c0;border-radius:.6rem;break-inside:avoid}
.punctuation-pair h3{font:600 1rem/1.35 Georgia,serif;margin:0 0 .7rem}
.pair-sides{display:grid;gap:.5rem}.pair-side{display:grid;gap:.25rem}
.pair-track{display:block;height:.7rem;overflow:hidden;border-radius:.35rem;background:#d8dfd7}
.pair-fill{display:block;height:100%}.pair-left{background:#28665d}.pair-right{background:#a35d35}
.pair-fill[data-nonzero="true"]{min-width:2px}.pair-value,.pair-difference,.pair-unavailable{font-size:.85rem;overflow-wrap:anywhere}
.pair-difference{font-weight:600;margin:.7rem 0 0}
@media(max-width:680px){.cards{grid-template-columns:1fr}}
@media(prefers-color-scheme:dark){body{background:#172721;color:#f2f0e5}.card,.punctuation-pair,.scroll,.interpretation{background:#20332d;border-color:#57746a}small{color:#c5d6c9}.notice{background:#29473f}.punctuation-comparison{border-color:#57746a}.pair-track{background:#425c51}.pair-left{background:#8bd2bd}.pair-right{background:#e6b184}}
@media print{
body{background:#fff;color:#111}
.punctuation-pair{break-inside:avoid}
.pair-fill{print-color-adjust:exact}
.skip{display:none}
/* Keep the on-screen semantic table, but print all nine columns as labelled cards.
   The 50rem screen min-width would otherwise clip ordinary A4/Letter pages. */
.scroll{overflow:visible;border:0}
table,tbody{display:block;width:100%;min-width:0}
thead{display:none}
tbody tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.15rem .75rem;
  border:1px solid #777;padding:.45rem .7rem;margin:.65rem 0;
  break-inside:avoid;page-break-inside:avoid}
tbody th[scope='row']{grid-column:1 / -1;display:block;min-width:0;
  overflow-wrap:anywhere;border-bottom:1px solid #777;padding:.35rem 0}
tbody td{display:block;min-width:0;padding:.25rem 0;overflow-wrap:anywhere;font-size:.84rem}
tbody td::before{display:block;font:700 .7rem/1.35 system-ui,sans-serif}
tbody td:nth-of-type(1)::before{content:"Left"}
tbody td:nth-of-type(2)::before{content:"Right"}
tbody td:nth-of-type(3)::before{content:"Unit"}
tbody td:nth-of-type(4)::before{content:"Difference"}
tbody td:nth-of-type(5)::before{content:"Difference unit"}
tbody td:nth-of-type(6)::before{content:"Status"}
tbody td:nth-of-type(7)::before{content:"Compatibility"}
tbody td:nth-of-type(8)::before{content:"Definition evidence"}
}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}"""
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>" +
            "<title>" + name + " · Scriptorium</title><style>" + css + "</style></head><body>" +
            "<a class='skip' href='#comparison'>Skip to comparison</a><main><p class='eyebrow'>Scriptorium / Private comparison</p>" +
            "<h1>" + name + "</h1><p class='lead'>Compare two local reports without uploading the books. " +
            "Values are exact JSON decimal observations; difference is right minus left.</p><p class='notice'>" +
            escape(comparison["scientific_boundary"]) + " Unavailable or method-incompatible values have no difference. " +
            "Percent differences are percentage points, never relative percent changes.</p>" +
            "<p>Imported JSON values and hashes are unauthenticated declarations. Rerun the analyzer on your original manuscript to verify them.</p>" +
            "<aside class='interpretation' aria-labelledby='interpretation-heading'><h2 id='interpretation-heading'>How to read these differences</h2><ul>" +
            notes_html + "</ul></aside><div class='cards'>" +
            source_card("Left report", comparison["left_source"]) + source_card("Right report", comparison["right_source"]) +
            "</div>" + punctuation_html + "<section id='comparison' tabindex='-1' aria-labelledby='metrics-heading'><h2 id='metrics-heading'>Measurements</h2>" +
            "<div class='scroll' tabindex='0' role='region' aria-label='Comparison measurements'>" +
            "<table><caption>29 source-free metric comparisons, values, units and definition evidence</caption><thead><tr>" +
            "<th scope='col'>Metric</th><th scope='col'>Left</th><th scope='col'>Right</th>" +
            "<th scope='col'>Unit</th><th scope='col'>Difference</th><th scope='col'>Difference unit</th><th scope='col'>Status</th>" +
            "<th scope='col'>Compatibility</th><th scope='col'>Definition evidence</th>" +
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div></section>" +
            "<footer><p>No tracking, server, manuscript text or FantLab parity claim.</p></footer></main></body></html>\n")


def _load_local_input(
    path: Path, kind: str, *, dictionary_words: list[str] | None = None,
    dictionary_profile: str | None = None,
) -> dict[str, object]:
    """Analyze a local manuscript/EPUB or validate a precomputed report.

    Never infer a private file type from its name, write intermediate bodies,
    or substitute an EPUB container digest for its extracted-body identity.
    """
    if kind == "json":
        return load_report(path)
    if kind == "text":
        body = _read_bounded_regular_file(path, MAX_ANALYSIS_BYTES, "manuscript")
    elif kind == "epub":
        body, _ = extract_epub(_read_bounded_regular_file(path, MAX_ARCHIVE_BYTES, "EPUB"))
    else:
        raise CompareError("unsupported local input type")
    return build_local_analysis(
        body, dictionary_words=dictionary_words, dictionary_profile=dictionary_profile,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two Reader JSON reports, UTF-8 texts, or EPUB XHTML-spine bodies.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    input_modes = parser.add_mutually_exclusive_group()
    input_modes.add_argument("--texts", action="store_true", help="Read two local UTF-8 manuscripts directly, not analysis JSON")
    input_modes.add_argument("--epubs", action="store_true", help="Read two local unencrypted EPUBs through bounded XHTML-spine extraction")
    parser.add_argument("--left-kind", choices=("json", "text", "epub"),
                        help="Explicit left input type for mixed local comparisons (requires --right-kind)")
    parser.add_argument("--right-kind", choices=("json", "text", "epub"),
                        help="Explicit right input type for mixed local comparisons (requires --left-kind)")
    parser.add_argument("--dictionary", type=Path,
                        help="shared local UTF-8 vocabulary dictionary for two raw inputs")
    parser.add_argument("--dictionary-profile", help="explicit shared vocabulary dictionary identity")
    parser.add_argument("--format", choices=("json", "html", "csv", "markdown"), default="html")
    parser.add_argument("--title", default="Two private analyses")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if (args.left_kind is None) != (args.right_kind is None):
        parser.error("both --left-kind and --right-kind are required")
    if args.left_kind is not None and (args.texts or args.epubs):
        parser.error("per-side input kinds cannot be combined with --texts or --epubs")
    if args.left_kind is not None:
        kinds = (args.left_kind, args.right_kind)
    elif args.texts:
        kinds = ("text", "text")
    elif args.epubs:
        kinds = ("epub", "epub")
    else:
        kinds = ("json", "json")
    if (args.dictionary is None) != (args.dictionary_profile is None):
        parser.error("--dictionary and --dictionary-profile must be supplied together")
    if args.dictionary is not None and "json" in kinds:
        parser.error("shared dictionary options require two raw TXT or EPUB inputs; analyze separately for JSON comparisons")
    dictionary_words = None
    if args.dictionary is not None:
        try:
            dictionary_words = _read_bounded_regular_file(
                args.dictionary, MAX_DICTIONARY_BYTES, "dictionary",
            ).decode("utf-8").splitlines()
        except (LocalInputError, OSError, UnicodeError):
            parser.error("invalid or unsupported UTF-8 dictionary")
    try:
        left = _load_local_input(args.left, kinds[0], dictionary_words=dictionary_words,
                                 dictionary_profile=args.dictionary_profile)
        right = _load_local_input(args.right, kinds[1], dictionary_words=dictionary_words,
                                  dictionary_profile=args.dictionary_profile)
        comparison = build_comparison(left, right)
        rendered = {"html": lambda: render_html(comparison, title=args.title),
                    "json": lambda: render_json(comparison),
                    "csv": lambda: render_csv(comparison),
                    "markdown": lambda: render_markdown(comparison, title=args.title)}[args.format]()
        if args.output is None:
            if args.format == "csv":
                write_csv_stdout(rendered)
            else:
                print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("comparison output already exists; choose another destination")
    except (LocalInputError, CompareError, EpubError):
        if kinds == ("text", "text"):
            parser.error("invalid or unsupported UTF-8 manuscripts; check the two input files")
        if kinds == ("epub", "epub"):
            parser.error("invalid or unsupported EPUB archives; check the two input files")
        if kinds == ("json", "json"):
            parser.error("invalid or unsupported local analysis JSON; check the two generated reports")
        parser.error("invalid or unsupported mixed local inputs; check the declared input kinds")
    except UnicodeDecodeError:
        parser.error("manuscripts must be UTF-8")
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        parser.error("unable to compare local analyses or create the report")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
