"""Measure the exact frozen Klim Samgin reconstruction without retaining prose."""
from __future__ import annotations

from decimal import Decimal
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

from . import klim_samgin_literary_body as freeze  # installs the public extraction stages
from .klim_samgin_literary_body_impl import _replay_verified_body
from .metrics import METRIC_CONTRACT_ID, METRIC_DEFINITIONS, SCHEMA_VERSION, analyze_deterministic_metrics
from .single_page_body import fetch_pinned_wikitext

BODY_SHA256 = "4f8b61e05cf7d96485d9edc0854d99d994da6ba146fabc3f6a3d509110ce4288"
BODY_CHARACTERS = 3_810_618
BODY_BYTES = 6_958_930
REFERENCES = {
    "fantlab.general.characters": "3789857",
    "fantlab.general.words": "531192",
    "fantlab.general.mean_word_length_chars": "5.35",
    "fantlab.general.mean_sentence_length_chars": "72.22",
    "fantlab.dialogue.mean_narration_sentence_length_chars": "100.85",
    "fantlab.dialogue.mean_dialogue_sentence_length_chars": "51.61",
    "fantlab.dialogue.share_percent": "41.69",
    "fantlab.dialogue.author_text_inside_dialogue_percent": "13.14",
    "fantlab.vocabulary.unique_words": "25241",
    "fantlab.vocabulary.active_dictionary": "21135",
    "fantlab.vocabulary.active_nondictionary": "4106",
    "fantlab.vocabulary.uasz_3000": "1279.70",
    "fantlab.vocabulary.uasz_10000": "2996.37",
    "fantlab.vocabulary.uasz_100000": "11446.80",
    **{f"fantlab.punctuation.{key}.per_1000_words": value for key, value in (
        ("comma", "176.19"), ("period", "60.76"), ("dash", "39.96"),
        ("exclamation", "8.93"), ("question", "11.89"), ("ellipsis", "8.04"),
        ("exclamation_ellipsis", "0.09"), ("question_ellipsis", "0.07"),
        ("triple_exclamation", "0.00"), ("question_exclamation", "0.00"),
        ("quote", "14.83"), ("parentheses", "0.11"), ("colon", "15.73"),
        ("semicolon", "4.03"),
    )},
}
UNBOUND = frozenset({
    "fantlab.vocabulary.active_dictionary", "fantlab.vocabulary.active_nondictionary",
    "fantlab.vocabulary.uasz_3000", "fantlab.vocabulary.uasz_10000",
    "fantlab.vocabulary.uasz_100000",
})
OPTIONAL = frozenset({
    "fantlab.dialogue.mean_narration_sentence_length_chars",
    "fantlab.dialogue.mean_dialogue_sentence_length_chars",
    "fantlab.dialogue.author_text_inside_dialogue_percent",
})


def _rows(analysis):
    metrics = analysis["metrics"]
    if set(metrics) != set(METRIC_DEFINITIONS) or len(metrics) != 29:
        raise ValueError("Klim metric inventory drift")
    if set(REFERENCES) != set(metrics) - {"scriptorium.general.sentences"}:
        raise ValueError("Klim reference inventory drift")
    rows = []
    for key in sorted(metrics):
        record = metrics[key]
        unit, _, compatibility = METRIC_DEFINITIONS[key]
        if record["unit"] != unit or record["compatibility_status"] != compatibility:
            raise ValueError("Klim metric definition drift")
        value = record["value"]
        reference = REFERENCES.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)):
            raise ValueError("invalid numeric metric")
        if key in UNBOUND:
            if value is not None:
                raise ValueError("dictionary-unbound metric must be null")
            status = "NOT_RUN_DICTIONARY_UNBOUND"
        elif value is None:
            if key not in OPTIONAL:
                raise ValueError("required metric missing")
            status = "UNAVAILABLE_NO_OBSERVATIONS"
        else:
            status = "DIAGNOSTIC_SOURCE_UNMATCHED" if reference is not None else "MEASURED_REFERENCE_UNAVAILABLE"
        delta = (str(Decimal(str(value)) - Decimal(reference))
                 if value is not None and reference is not None else None)
        rows.append({"metric_id": key, "actual": value, "unit": unit,
                     "compatibility_status": compatibility, "fantlab_display": reference,
                     "actual_minus_fantlab_display_decimal": delta, "result": status})
    return rows


def _check_pin(manifest):
    freeze.validate_manifest(manifest)
    identity = manifest["composite_identity"]
    if (identity["raw_sha256"] != BODY_SHA256
            or identity["normalized_sha256"] != BODY_SHA256
            or identity["character_count_including_spaces"] != BODY_CHARACTERS
            or identity["normalized_character_count_including_spaces"] != BODY_CHARACTERS
            or identity["utf8_byte_count"] != BODY_BYTES):
        raise ValueError("Klim composite differs from retained canonical pin")


def build_diagnostic(revisions, dependency, body_surface, direct, lst, resolution, manifest,
                     *, fetcher=fetch_pinned_wikitext, scope_output: Path | None = None,
                     scope_comparison_output: Path | None = None,
                     dash_inventory_output: Path | None = None):
    _check_pin(manifest)
    if len(revisions) != 4 or any(
        item.get("legal_basis") != "public_domain_original_russian_work"
        for item in [*revisions, dependency]
    ):
        raise ValueError("Klim source rights basis not established")
    receipt, body = _replay_verified_body(
        revisions, dependency, body_surface, direct, lst, resolution, manifest, fetcher=fetcher,
    )
    if (len(body) != BODY_CHARACTERS or len(body.encode("utf-8")) != BODY_BYTES
            or sha256(body.encode("utf-8")).hexdigest() != BODY_SHA256
            or receipt.get("verified") is not True
            or receipt.get("source_text_included") is not False):
        raise ValueError("Klim verified body identity drift")
    analysis = analyze_deterministic_metrics(body)
    if (analysis["schema_version"] != SCHEMA_VERSION
            or analysis["metric_contract_id"] != METRIC_CONTRACT_ID
            or analysis["normalized_sha256"] != BODY_SHA256
            or analysis["dependencies"]["vocabulary_dictionary"] is not None
            or analysis["metrics"]["fantlab.general.characters"]["value"] != BODY_CHARACTERS):
        raise ValueError("Klim analyzer identity drift")
    diagnostic = {
        "diagnostic_version": "scriptorium-klim-samgin-field-diagnostic-v1",
        "candidate_id": "gorky-klim-samgin-ru",
        "source_text_included": False,
        "source_text_committed": False,
        "body_identity": {"raw_sha256": BODY_SHA256, "normalized_sha256": BODY_SHA256,
                          "character_count_including_spaces": BODY_CHARACTERS,
                          "utf8_byte_count": BODY_BYTES,
                          "parent_revision_ids": [5733765, 5198033, 5138882, 5724453],
                          "dependency_revision_id": 2366546,
                          "evidence_class": "candidate_specific_inferred_reconstruction"},
        "scriptorium": {"schema_version": SCHEMA_VERSION, "metric_contract_id": METRIC_CONTRACT_ID,
                        "profiles": analysis["profiles"], "python_version": platform.python_version(),
                        "vocabulary_dictionary_dependency": None},
        "fantlab": {"analysis_url": "https://fantlab.ru/work427585/lp",
                    "analysis_date": "2022-09-19", "reference_observed_date": "2026-12-04",
                    "source_edition_disclosed": False, "source_bytes_disclosed": False},
        "comparison_policy": {"class": "diagnostic_unmatched_source",
                              "rounding_evidence": "UNKNOWN",
                              "delta": "decimal difference between calculated and displayed values; not a parity test"},
        "metric_rows": _rows(analysis),
        "gates": {"calibration_size_met": True, "historical_render_equivalence_proven": False,
                  "fantlab_source_edition_match": "unknown", "m2_parity_admissible": False,
                  "m2_weight": 0, "public_reader_release": "REQUIRES_SEPARATE_REVIEW"},
    }
    if dash_inventory_output is not None:
        write_new(dash_inventory_output, build_dash_inventory(body, analysis))
    if scope_comparison_output is not None:
        write_new(scope_comparison_output, build_scope_comparison(body, manifest, analysis))
    if scope_output is not None:
        from .klim_samgin_scope import build_scope_inventory

        write_new(scope_output, build_scope_inventory(body, manifest))
    return receipt, diagnostic



def dash_position_counts(text):
    """Classify counted dash glyphs, not their grammatical or dialogue roles."""
    import re
    from .text import normalize_text, word_tokens
    from .metrics import punctuation_counts

    normalized = normalize_text(text)
    glyphs = "-‐‑‒–—"
    excluded = {token.start + i for token in word_tokens(normalized)
                for i, char in enumerate(token.text) if char == "-"}
    # A paragraph begins at the first non-whitespace character after a blank
    # line or the start of the document. Single line breaks are not paragraphs.
    leading = {match.end() for match in
               re.finditer(r"(?:\A|\n[^\S\n]*\n)\s*(?=\S)", normalized)}
    buckets = ("paragraph_leading", "between_alnum", "whitespace_adjacent", "other")
    by_glyph = {f"U+{ord(glyph):04X}": dict.fromkeys(buckets, 0) for glyph in glyphs}
    for index, char in enumerate(normalized):
        if char not in glyphs or index in excluded:
            continue
        left = normalized[index - 1] if index else ""
        right = normalized[index + 1] if index + 1 < len(normalized) else ""
        if index in leading:
            bucket = "paragraph_leading"
        elif left.isalnum() and right.isalnum():
            bucket = "between_alnum"
        elif left.isspace() or right.isspace():
            bucket = "whitespace_adjacent"
        else:
            bucket = "other"
        by_glyph[f"U+{ord(char):04X}"][bucket] += 1
    totals = {bucket: sum(row[bucket] for row in by_glyph.values()) for bucket in buckets}
    counted = sum(totals.values())
    if counted != punctuation_counts(normalized)["dash"]:
        raise ValueError("Klim dash position reconciliation failed")
    return {"counted_by_glyph_and_position": by_glyph,
            "counted_by_position": totals, "counted_dash_total": counted,
            "excluded_token_internal_ascii_hyphens": len(excluded)}


def build_dash_inventory(body, analysis):
    """Bind the descriptive inventory to the previously reviewed exact composite."""
    from .metrics import PUNCTUATION_PROFILE

    if (sha256(body.encode("utf-8")).hexdigest() != BODY_SHA256
            or analysis["normalized_sha256"] != BODY_SHA256
            or analysis["profiles"]["punctuation"] != PUNCTUATION_PROFILE
            or PUNCTUATION_PROFILE != "scriptorium-punctuation-v2"):
        raise ValueError("Klim dash inventory identity drift")
    result = dash_position_counts(body)
    words = analysis["metrics"]["fantlab.general.words"]["value"]
    dash = analysis["metrics"]["fantlab.punctuation.dash.per_1000_words"]["raw_count"]
    if words != 558_916 or dash != 34_516 or result["counted_dash_total"] != dash:
        raise ValueError("Klim retained dash or word count drift")
    return {
        "inventory_version": "scriptorium-klim-samgin-dash-positions-v1",
        "body_sha256": BODY_SHA256,
        "profiles": analysis["profiles"],
        "word_count": words,
        "position_policy": "paragraph-leading first; then between alphanumeric characters; then adjacent whitespace; otherwise other. Not grammatical attribution.",
        "inventory": result,
        "source_text_included": False,
        "fantlab_input_identity": "UNKNOWN",
        "m2_parity_admissible": False,
        "corpus_admission": False,
        "public_reader_release": "REQUIRES_SEPARATE_REVIEW",
    }


SCOPE_METRICS = (
    "fantlab.general.characters",
    "fantlab.general.words",
    "scriptorium.general.sentences",
    "fantlab.general.mean_sentence_length_chars",
    "fantlab.dialogue.share_percent",
)


def build_scope_comparison(body, manifest, baseline):
    """Measure an exact, source-bound counterfactual; never change the canonical body."""
    from .klim_samgin_scope import split_notes_candidate, build_scope_inventory

    inventory = build_scope_inventory(body, manifest)
    result = {
        "comparison_version": "scriptorium-klim-samgin-part4-sensitivity-v1",
        "scope_inventory": inventory,
        "status": "NOT_RUN_BOUNDARY_UNRESOLVED",
        "comparison_class": "counterfactual_source_unmatched",
        "source_text_included": False,
        "sketch_content_identity": "NOT_VERIFIED",
        "print_collation": "NOT_RUN",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admission": False,
        "m2_parity_admissible": False,
        "public_reader_release": "REQUIRES_SEPARATE_REVIEW",
    }
    split = split_notes_candidate(body, manifest)
    if split is None:
        return result
    prefix, label, tail = split
    # Keep both narrative and tail byte-for-byte; remove only the standalone
    # label plus its following paragraph separator in the inclusive variant.
    inclusive = prefix + "\n\n" + tail
    exclusive = prefix
    analyses = {
        "canonical": (body, baseline),
        "notes_included_label_excluded": (inclusive, analyze_deterministic_metrics(inclusive)),
        "notes_excluded": (exclusive, analyze_deterministic_metrics(exclusive)),
    }
    scopes = {}
    for name, (source, analysis) in analyses.items():
        digest = sha256(source.encode("utf-8")).hexdigest()
        if (analysis["schema_version"] != SCHEMA_VERSION
                or analysis["metric_contract_id"] != METRIC_CONTRACT_ID
                or analysis["profiles"] != baseline["profiles"]
                or analysis["normalized_sha256"] != digest
                or analysis["dependencies"]["vocabulary_dictionary"] is not None
                or analysis["metrics"]["fantlab.general.characters"]["value"] != len(source)):
            raise ValueError("Klim scope comparison analyzer identity drift")
        rows = {row["metric_id"]: row for row in _rows(analysis)}
        scopes[name] = {
            "identity": {"sha256": digest, "characters_including_spaces": len(source)},
            "metric_rows": [rows[key] for key in SCOPE_METRICS],
        }
    def delta(left, right):
        return str(Decimal(str(left)) - Decimal(str(right))) if left is not None and right is not None else None

    with_notes = scopes["notes_included_label_excluded"]["metric_rows"]
    without_notes = scopes["notes_excluded"]["metric_rows"]
    result.update({
        "status": "MEASURED_COUNTERFACTUAL_NOT_PARITY",
        "scope_policy": "exact Parts I-III plus Part IV; remove one standalone label and one separator, then optionally remove the entire candidate tail and its preceding separator",
        "scriptorium": {"schema_version": SCHEMA_VERSION, "metric_contract_id": METRIC_CONTRACT_ID,
                        "profiles": baseline["profiles"], "python_version": platform.python_version(),
                        "vocabulary_dictionary_dependency": None},
        "fantlab": {"analysis_url": "https://fantlab.ru/work427585/lp",
                    "analysis_date": "2022-09-19", "reference_observed_date": "2026-12-04"},
        "heading_and_separator_characters_removed": len(label) + 2,
        "tail_and_separator_characters_removed": len(tail) + 2,
        "scopes": scopes,
        "notes_excluded_minus_notes_included": [
            {"metric_id": left["metric_id"], "unit": left["unit"],
             "delta_decimal": delta(left["actual"], right["actual"])}
            for left, right in zip(without_notes, with_notes, strict=True)
        ],
    })
    return result


def write_new(path: Path, artifact):
    data = json.dumps(artifact, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(data)
