"""Privacy-safe local analysis with JSON, standalone HTML, Markdown and CSV output."""

from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from decimal import Decimal
from html import escape
import io
import json
import math
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Callable, Final, Iterable, TextIO

from .metrics import METRIC_CONTRACT_ID, METRIC_DEFINITIONS, analyze_deterministic_metrics
from .metric_labels import METRIC_LABELS, METRIC_LABELS_RU
from .csv_safety import safe_csv_text, write_csv_stdout


LOCAL_ANALYSIS_SCHEMA: Final = "scriptorium-local-analysis-v1"
LOCAL_CSV_SCHEMA: Final = "scriptorium-local-analysis-csv-v1"
REPRESENTATIVE_CHARACTERS: Final = 300_000
MAX_ANALYSIS_BYTES: Final = 32 * 1024 * 1024
MAX_DICTIONARY_BYTES: Final = 8 * 1024 * 1024


class LocalInputError(ValueError):
    """An intentionally safe, path-free local file rejection."""


def build_local_analysis(
    source_bytes: bytes,
    *,
    dictionary_words: Iterable[str] | None = None,
    dictionary_profile: str | None = None,
    scriptorium_revision: str | None = None,
) -> dict[str, object]:
    """Analyze UTF-8 source bytes without embedding source text in the result."""

    text = source_bytes.decode("utf-8")
    analysis = analyze_deterministic_metrics(
        text,
        dictionary_words=dictionary_words,
        dictionary_profile=dictionary_profile,
    )
    normalized_characters = analysis["metrics"]["fantlab.general.characters"]["value"]
    if isinstance(normalized_characters, bool) or not isinstance(normalized_characters, int):
        raise ValueError("engine character count must be an integer")
    meets_threshold = normalized_characters >= REPRESENTATIVE_CHARACTERS

    return {
        "schema_version": LOCAL_ANALYSIS_SCHEMA,
        "metric_contract_id": analysis["metric_contract_id"],
        "source": {
            "raw_sha256": sha256(source_bytes).hexdigest(),
            "byte_count": len(source_bytes),
            "normalized_sha256": analysis["normalized_sha256"],
            "normalized_character_count": normalized_characters,
            "source_text_embedded": False,
        },
        "analyzer": {
            "scriptorium_revision": _none_if_blank(scriptorium_revision),
            "profiles": analysis["profiles"],
            "dependencies": analysis["dependencies"],
        },
        "representativeness": {
            "calibration_threshold_characters": REPRESENTATIVE_CHARACTERS,
            "meets_calibration_threshold": meets_threshold,
            "note": (
                "Length meets the standing calibration/profile corpus floor; legal and provenance "
                "admission remain separate gates."
                if meets_threshold
                else "Short input is valid for local analysis but is less representative for "
                "author/profile or parity-corpus use."
            ),
        },
        "metrics": analysis["metrics"],
    }


def render_html(artifact: dict[str, object], *, title: str | None = None, saved_artifact: bool = False) -> str:
    """Render one local-analysis artifact as deterministic standalone HTML."""

    if artifact.get("schema_version") != LOCAL_ANALYSIS_SCHEMA:
        raise ValueError("unsupported local analysis schema")
    source = _mapping(artifact.get("source"), "source")
    analyzer = _mapping(artifact.get("analyzer"), "analyzer")
    representativeness = _mapping(artifact.get("representativeness"), "representativeness")
    metrics = _mapping(artifact.get("metrics"), "metrics")
    if source.get("source_text_embedded") is not False:
        raise ValueError("local analysis must not embed source text")
    _validate_local_artifact(artifact, source, analyzer, representativeness, metrics)

    display_title = _nonempty_text(title) if title is not None else "Scriptorium local analysis"
    groups = (
        ("General", _rows(metrics, ("fantlab.general.", "scriptorium.general."))),
        ("Dialogue", _rows(metrics, ("fantlab.dialogue.",))),
        ("Vocabulary", _rows(metrics, ("fantlab.vocabulary.",))),
        ("Punctuation", _rows(metrics, ("fantlab.punctuation.",))),
    )
    # Key figures are taken from the *same* current metric artifact as the tables.
    # This is a reader-first summary, not another calculation or a quality score.
    highlight_fields = (
        ("Words", "fantlab.general.words"),
        ("Sentences · Scriptorium", "scriptorium.general.sentences"),
        ("Dialogue share", "fantlab.dialogue.share_percent"),
        ("Distinct surface words", "fantlab.vocabulary.unique_words"),
    )
    overview = '<section aria-labelledby="highlights-heading"><h2 id="highlights-heading">At a glance</h2><dl class="highlights">'
    for label, metric_id in highlight_fields:
        metric = _mapping(metrics.get(metric_id), metric_id)
        value = _format_value(metric.get("value"))
        unit = _human_unit(str(metric.get("unit", "")))
        overview += (
            '<div class="highlight">'
            f'<dt>{escape(label)}<span class="metric-label-ru" lang="ru">'
            f'{escape(METRIC_LABELS_RU[metric_id])}</span></dt>'
            f'<dd>{escape(value)} <span class="highlight-unit">{escape(unit) if value != "Unavailable" else ""}</span></dd>'
            '</div>'
        )
    overview += '</dl></section>'
    dialogue_chart = _render_dialogue_chart(metrics)
    punctuation_chart = _render_punctuation_chart(metrics)
    included = {metric_id for _, rows in groups for metric_id, _ in rows}
    other = [(metric_id, _mapping(metrics[metric_id], metric_id))
             for metric_id in sorted(metrics) if metric_id not in included]
    groups = (*groups, ("Other", other))
    sections = "".join(_render_metric_group(name, rows) for name, rows in groups if rows)
    profiles = _mapping(analyzer.get("profiles"), "analyzer.profiles")
    profiles_html = "".join(
        f"<dt>{escape(str(key))}</dt><dd><code>{escape(str(value))}</code></dd>"
        for key, value in sorted(profiles.items())
    )
    threshold_state = (
        "Meets the 300,000-character calibration floor"
        if representativeness.get("meets_calibration_threshold") is True
        else "Short input — valid analysis, limited representativeness"
    )
    dependency = _mapping(analyzer.get("dependencies"), "analyzer.dependencies")
    dictionary_dependency = dependency.get("vocabulary_dictionary")
    if dictionary_dependency is None:
        dictionary_html = "<p><strong>Vocabulary dictionary:</strong> not supplied; dictionary-dependent rows are not run.</p>"
    else:
        dep = _mapping(dictionary_dependency, "vocabulary_dictionary")
        dictionary_html = (
            "<p><strong>Vocabulary dictionary:</strong> "
            f"{escape(str(dep.get('profile')))} · {escape(str(dep.get('lexeme_count')))} normalized lexemes · "
            f"<code>{escape(str(dep.get('normalized_lexemes_sha256')))}</code></p>"
        )

    revision = analyzer.get("scriptorium_revision")
    revision_html = "not recorded" if revision is None else f"<code>{escape(str(revision))}</code>"
    note = escape(str(representativeness.get("note", "")))
    saved_note = (
        '<p class="badge"><strong>Imported saved JSON:</strong> hashes, metric values and '
        'algorithm versions are declarations in this file, not authenticated or replay-verified. '
        'To check against your manuscript, rerun the analyzer on the '
        'original text and compare the results. This is not FantLab parity.</p>'
        if saved_artifact else ""
    )
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(display_title)}</title>
<style>
:root {{ color-scheme: light dark; font-family: Georgia, 'Times New Roman', serif; line-height: 1.5; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: Canvas; color: CanvasText; }}
main, footer {{ max-width: 76rem; margin: auto; padding: 1.25rem; }}
h1, h2 {{ line-height: 1.15; }}
.eyebrow {{ font: 700 .8rem/1.2 system-ui, sans-serif; letter-spacing: .08em; text-transform: uppercase; }}
.lead {{ max-width: 62ch; font-size: 1.12rem; }}
.badge {{ display: inline-block; border: 1px solid currentColor; border-radius: 999px; padding: .25rem .6rem; font: 600 .85rem/1.3 system-ui, sans-serif; }}
.meta {{ border-block: 1px solid color-mix(in srgb, CanvasText 20%, Canvas); padding-block: 1rem; }}
.highlights {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr)); gap: .85rem; margin: 1rem 0 2rem; }}
.highlight {{ padding: 1rem 1.2rem; border: 1px solid color-mix(in srgb, CanvasText 25%, Canvas); border-radius: .65rem; min-width: 0; }}
.highlight dt {{ font: 600 .88rem/1.4 system-ui, sans-serif; }}
.highlight dd {{ margin: .45rem 0 0; font: 700 clamp(1.25rem, 3vw, 2rem)/1.2 system-ui, sans-serif; overflow-wrap: anywhere; }}
.highlight-unit {{ font: 400 .75rem/1.35 system-ui, sans-serif; }}
.dialogue-figure {{ border-block: 1px solid color-mix(in srgb, CanvasText 22%, Canvas); padding-block: 1rem 1.5rem; margin-block-end: 1.5rem; }}
.dialogue-figure > p {{ max-width: 74ch; }}
.dialogue-track {{ display: block; width: min(100%, 40rem); height: 1.1rem; background: color-mix(in srgb, CanvasText 12%, Canvas); border: 1px solid currentColor; border-radius: .4rem; overflow: hidden; }}
.dialogue-fill {{ display: block; height: 100%; background: currentColor; }}
.dialogue-fill[data-nonzero="true"] {{ min-width: 2px; }}
.dialogue-value, .dialogue-missing {{ font: .9rem/1.5 system-ui, sans-serif; }}
@media (forced-colors: active) {{ .dialogue-fill {{ background: Highlight; }} }}
@media print {{ .dialogue-fill {{ print-color-adjust: exact; }} }}
.punctuation-figure {{ border-block: 1px solid color-mix(in srgb, CanvasText 22%, Canvas); padding-block: 1rem 1.5rem; margin-block-end: 1.5rem; }}
.punctuation-figure > p {{ max-width: 74ch; }}
.punctuation-chart {{ list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); gap: .7rem; }}
.punctuation-item {{ min-width: 0; border: 1px solid color-mix(in srgb, CanvasText 22%, Canvas); border-radius: .5rem; padding: .75rem 1rem; display: grid; align-content: start; gap: .4rem; }}
.punctuation-title {{ font: 600 .9rem/1.4 system-ui, sans-serif; }}
.punctuation-track {{ display: block; height: .7rem; background: color-mix(in srgb, CanvasText 12%, Canvas); border-radius: .3rem; overflow: hidden; }}
.punctuation-fill {{ display: block; height: 100%; background: currentColor; }}
.punctuation-fill[data-nonzero="true"] {{ min-width: 2px; }}
.punctuation-value, .punctuation-missing {{ font: .82rem/1.4 system-ui, sans-serif; overflow-wrap: anywhere; }}
@media print {{ .punctuation-item {{ break-inside: avoid; }} .punctuation-fill {{ print-color-adjust: exact; }} }}
.table-wrap {{ overflow-x: auto; margin-block: 1rem 2rem; }}
.metric-label {{ display: block; font-weight: 700; }}
.metric-label-ru {{ display: block; font: 400 .85rem/1.4 system-ui, sans-serif; color: color-mix(in srgb, CanvasText 78%, Canvas); margin-block-start: .15rem; }}
.metric-id {{ display: block; font-size: .78em; font-weight: 400; color: color-mix(in srgb, CanvasText 72%, Canvas); margin-block-start: .2rem; }}
table {{ border-collapse: collapse; width: 100%; min-width: 48rem; font-family: system-ui, sans-serif; }}
th, td {{ padding: .65rem .75rem; border-bottom: 1px solid color-mix(in srgb, CanvasText 18%, Canvas); text-align: left; vertical-align: top; }}
th {{ font-weight: 700; }}
code {{ overflow-wrap: anywhere; }}
.skip-link:not(:focus) {{ position: absolute; clip-path: inset(50%); width: 1px; height: 1px; overflow: hidden; }}
.skip-link:focus {{ position: absolute; z-index: 10; margin: .5rem; padding: .75rem; background: Canvas; }}
*:focus-visible {{ outline: 3px solid currentColor; outline-offset: 3px; }}
@media (prefers-reduced-motion: reduce) {{ * {{ scroll-behavior: auto !important; }} }}
</style>
</head>
<body>
<a class="skip-link" href="#main-content">Skip to analysis</a>
<main id="main-content" tabindex="-1">
<p class="eyebrow">Scriptorium · local-only deterministic analysis</p>
<h1>{escape(display_title)}</h1>
<p class="lead">Explore literary statistics in everyday language, with English and Russian labels for all 29 registered metrics and exact machine IDs beneath each label. Canonical units are unchanged. FantLab-namespaced rows are inferred compatibility candidates, not parity claims. Source text is not embedded in this report.</p>
<p class="badge">{escape(threshold_state)}</p>
{saved_note}
{overview}
{dialogue_chart}
{punctuation_chart}
<div class="meta">
<p><strong>Raw SHA-256:</strong> <code>{escape(str(source.get('raw_sha256')))}</code></p>
<p><strong>Normalized SHA-256:</strong> <code>{escape(str(source.get('normalized_sha256')))}</code></p>
<p><strong>Bytes / normalized characters:</strong> {escape(str(source.get('byte_count')))} / {escape(str(source.get('normalized_character_count')))}</p>
<p><strong>Scriptorium revision:</strong> {revision_html}</p>
{dictionary_html}
<p><strong>Representativeness:</strong> {note}</p>
<details><summary>Analysis profiles</summary><dl>{profiles_html}</dl></details>
<p><strong>Unavailable is not zero.</strong> A null metric may need a dictionary, a nonzero
word/sentence denominator, or a complete vocabulary window. No null is a parity pass.</p>
<p><strong>Numeric display:</strong> Floating-point values retain their JSON round-trip decimal representation. Digits describe deterministic output, not measurement accuracy or FantLab parity.</p>
</div>
{sections}
</main>
<footer>Local analysis only. Corpus admission, legal provenance and FantLab source identity are separate gates.</footer>
</body>
</html>
'''



def _markdown_text(value: object) -> str:
    """Escape one single-line value as untrusted Markdown/HTML text."""
    collapsed = " ".join(str(value).split())
    sanitized = escape(collapsed, quote=False)
    specials = {"\\", "|", "*", "_", "[", "]", chr(96)}
    return "".join("\\" + char if char in specials else char for char in sanitized)


def render_markdown(artifact: dict[str, object], *, title: str | None = None) -> str:
    """Render a source-free, reproducible, human-readable 29-metric report.

    This is a presentation of the current inferred/extension metric artifact,
    not a second engine, a new evidence profile or a FantLab parity result.
    """
    if artifact.get("schema_version") != LOCAL_ANALYSIS_SCHEMA:
        raise ValueError("unsupported local analysis schema")
    source = _mapping(artifact.get("source"), "source")
    if source.get("source_text_embedded") is not False:
        raise ValueError("local analysis must not embed source text")
    analyzer = _mapping(artifact.get("analyzer"), "analyzer")
    profiles = _mapping(analyzer.get("profiles"), "analyzer.profiles")
    dependencies = _mapping(analyzer.get("dependencies"), "analyzer.dependencies")
    representativeness = _mapping(artifact.get("representativeness"), "representativeness")
    metrics = _mapping(artifact.get("metrics"), "metrics")
    if set(metrics) != set(METRIC_LABELS):
        raise ValueError("local Markdown requires all 29 current metrics")
    _validate_local_artifact(artifact, source, analyzer, representativeness, metrics)

    def required(value: object, label: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} must be non-empty text")
        return _markdown_text(value)

    for digest_name in ("raw_sha256", "normalized_sha256"):
        digest = source.get(digest_name)
        if not isinstance(digest, str) or len(digest) != 64 or any(
            char not in "0123456789abcdef" for char in digest
        ):
            raise ValueError(f"source.{digest_name} must be a SHA-256 digest")
    for count_name in ("byte_count", "normalized_character_count"):
        count = source.get(count_name)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"source.{count_name} must be a nonnegative integer")
    threshold = representativeness.get("meets_calibration_threshold")
    if not isinstance(threshold, bool):
        raise ValueError("representativeness must be explicitly true or false")

    display_title = _nonempty_text(title) if title is not None else "Scriptorium local analysis"
    status = (
        "At least 300,000 normalized characters; legal and edition admission NOT established."
        if threshold else
        "Short input: valid local analysis, limited author-profile representativeness."
    )
    lines = [
        "# " + _markdown_text(display_title),
        "",
        "> **Scientific status:** deterministic inferred/extension measurements,",
        "> **NOT** verified FantLab parity. No manuscript text is embedded.",
        "",
        "**Representativeness:** " + status,
        "",
        "## Provenance and method",
        "",
        "- Raw SHA-256: " + source["raw_sha256"],
        "- Normalized SHA-256: " + source["normalized_sha256"],
        "- Input bytes: " + str(source["byte_count"]),
        "- Normalized characters (including spaces): " + str(source["normalized_character_count"]),
        "- Metric contract: " + required(artifact.get("metric_contract_id"), "metric contract"),
        "- Scriptorium revision: " + (
            required(analyzer["scriptorium_revision"], "revision")
            if analyzer.get("scriptorium_revision") is not None else "not recorded"
        ),
    ]
    for key in ("normalization", "metrics", "dialogue", "vocabulary", "punctuation"):
        lines.append("- " + key.capitalize() + " profile: " + required(profiles.get(key), key))
    dictionary = dependencies.get("vocabulary_dictionary")
    if dictionary is None:
        lines.append("- Dictionary: not supplied; dictionary-dependent metrics are unavailable.")
    else:
        dictionary = _mapping(dictionary, "vocabulary_dictionary")
        lines.append("- Dictionary profile: " + required(dictionary.get("profile"), "dictionary profile"))
        lines.append("- Dictionary lexeme SHA-256: " + required(
            dictionary.get("normalized_lexemes_sha256"), "dictionary hash"
        ))
        lines.append("- Normalized dictionary lexemes: " + str(dictionary.get("lexeme_count")))
    lines += [
        "",
        "**Unknown is not zero.** Unavailable values can reflect missing dictionary,",
        "insufficient text or a zero denominator. Decimal digits reflect deterministic",
        "output, not known FantLab precision. A source-matched benchmark and rights",
        "evidence are separate requirements.",
        "",
    ]
    for group, prefixes in (
        ("General", ("fantlab.general.", "scriptorium.general.")),
        ("Dialogue", ("fantlab.dialogue.",)),
        ("Vocabulary", ("fantlab.vocabulary.",)),
        ("Punctuation", ("fantlab.punctuation.",)),
    ):
        lines += [
            "## " + group, "",
            "| Metric | Metric ID | Value | Unit | Evidence status | Raw count |",
            "| :-- | :-- | --: | :-- | :-- | --: |",
        ]
        for metric_id, row in _rows(metrics, prefixes):
            evidence = row.get("compatibility_status")
            if evidence not in ("inferred", "extension"):
                raise ValueError("local report must remain inferred or extension")
            unit = required(row.get("unit"), "metric unit")
            raw_count = _csv_number(row.get("raw_count"))
            lines.append(
                "| " + _markdown_text(METRIC_LABELS[metric_id]) +
                " | " + metric_id +
                " | " + _markdown_text(_format_value(row.get("value"))) +
                " | " + unit +
                " | " + evidence +
                " | " + (raw_count if raw_count else "Unavailable") + " |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_csv(artifact: dict[str, object]) -> str:
    """Render stable, spreadsheet-safe derived rows without manuscript text.

    Metadata is repeated per metric so any filtered CSV subset remains attributable
    to its exact source digest and algorithm profiles. Numeric values retain Python's
    round-trip representation, consistent with JSON and HTML numeric values.
    """

    if artifact.get("schema_version") != LOCAL_ANALYSIS_SCHEMA:
        raise ValueError("unsupported local analysis schema")
    source = _mapping(artifact.get("source"), "source")
    if source.get("source_text_embedded") is not False:
        raise ValueError("local analysis must not embed source text")
    analyzer = _mapping(artifact.get("analyzer"), "analyzer")
    profiles = _mapping(analyzer.get("profiles"), "analyzer.profiles")
    dependencies = _mapping(analyzer.get("dependencies"), "analyzer.dependencies")
    metrics = _mapping(artifact.get("metrics"), "metrics")
    if set(metrics) != set(METRIC_LABELS):
        raise ValueError("local-analysis-csv-v1 requires all 29 current metrics")
    representativeness = _mapping(artifact.get("representativeness"), "representativeness")
    _validate_local_artifact(artifact, source, analyzer, representativeness, metrics)
    dictionary = dependencies.get("vocabulary_dictionary")
    if dictionary is not None:
        dictionary = _mapping(dictionary, "analyzer.dependencies.vocabulary_dictionary")

    columns = (
        "metric_id", "value", "unit", "status", "definition_evidence", "raw_count",
        "csv_schema_version", "metric_contract_id", "raw_sha256", "normalized_sha256",
        "scriptorium_revision", "normalization_profile", "metrics_profile", "dialogue_profile",
        "vocabulary_profile", "punctuation_profile", "dictionary_profile",
        "dictionary_sha256",
    )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    identity = {
        "csv_schema_version": LOCAL_CSV_SCHEMA,
        "scriptorium_revision": _csv_text(analyzer.get("scriptorium_revision")),
        "metric_contract_id": _csv_required_text(artifact.get("metric_contract_id"), "metric_contract_id"),
        "raw_sha256": _csv_required_text(source.get("raw_sha256"), "source.raw_sha256"),
        "normalized_sha256": _csv_required_text(source.get("normalized_sha256"), "source.normalized_sha256"),
        "normalization_profile": _csv_required_text(profiles.get("normalization"), "normalization profile"),
        "metrics_profile": _csv_required_text(profiles.get("metrics"), "metrics profile"),
        "dialogue_profile": _csv_required_text(profiles.get("dialogue"), "dialogue profile"),
        "vocabulary_profile": _csv_required_text(profiles.get("vocabulary"), "vocabulary profile"),
        "punctuation_profile": _csv_required_text(profiles.get("punctuation"), "punctuation profile"),
        "dictionary_profile": _csv_text(dictionary.get("profile") if dictionary else None),
        "dictionary_sha256": _csv_text(dictionary.get("normalized_lexemes_sha256") if dictionary else None),
    }
    for metric_id in sorted(metrics):
        metric = _mapping(metrics[metric_id], metric_id)
        status = metric.get("compatibility_status")
        if status not in ("inferred", "extension"):
            raise ValueError(f"metric {metric_id} has unsupported compatibility status")
        writer.writerow({
            **identity,
            "metric_id": _csv_text(metric_id),
            "value": _csv_number(metric.get("value")),
            "unit": _csv_required_text(metric.get("unit"), "metric unit"),
            "status": status,
            "definition_evidence": _csv_required_text(metric.get("definition_evidence"), "definition evidence"),
            "raw_count": _csv_number(metric.get("raw_count")),
        })
    return output.getvalue()


def _csv_number(value: object) -> str:
    if value is None:
        return ""  # Unknown is a blank cell, never zero.
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("metric numeric value must be int, finite float or null")
    if isinstance(value, (float, Decimal)) and not math.isfinite(value):
        raise ValueError("metric numeric value must be finite")
    return str(value)


def _csv_required_text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    return _csv_text(value)


def _csv_text(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("metric identity field must be text or null")
    return safe_csv_text(value)

def _validate_local_artifact(
    artifact: dict[str, object],
    source: dict[str, object],
    analyzer: dict[str, object],
    representativeness: dict[str, object],
    metrics: dict[str, object],
) -> None:
    """Fail closed on contradictory HTML, Markdown and CSV report contracts.

    This checks source-free metadata consistency, NOT whether a caller's digest
    actually identifies the original manuscript or FantLab's input.
    """
    if artifact.get("metric_contract_id") != METRIC_CONTRACT_ID:
        raise ValueError("unsupported local metric contract")
    if not set(METRIC_LABELS).issubset(metrics):
        raise ValueError("local HTML requires all 29 current metric IDs")
    # HTML has always allowed inspectable future Scriptorium extensions in
    # "Other"; unrecognized FantLab or unqualified metric IDs cannot masquerade
    # as validated compatibility rows.
    if any(type(metric_id) is not str or not metric_id.startswith("scriptorium.")
           for metric_id in set(metrics) - set(METRIC_LABELS)):
        raise ValueError("local HTML rejects unregistered metric namespaces")
    for digest_name in ("raw_sha256", "normalized_sha256"):
        digest = source.get(digest_name)
        if (type(digest) is not str or len(digest) != 64
                or any(char not in "0123456789abcdef" for char in digest)):
            raise ValueError("local HTML requires valid SHA-256 identifiers")
    for count_name in ("byte_count", "normalized_character_count"):
        count = source.get(count_name)
        if type(count) is not int or count < 0:
            raise ValueError("local HTML requires nonnegative source counts")
    if (representativeness.get("calibration_threshold_characters") != REPRESENTATIVE_CHARACTERS
            or type(representativeness.get("meets_calibration_threshold")) is not bool
            or representativeness["meets_calibration_threshold"] !=
               (source["normalized_character_count"] >= REPRESENTATIVE_CHARACTERS)):
        raise ValueError("local HTML representativeness conflicts with source count")
    profiles = _mapping(analyzer.get("profiles"), "analyzer.profiles")
    for name in ("normalization", "metrics", "dialogue", "vocabulary", "punctuation"):
        if type(profiles.get(name)) is not str or not profiles[name].strip():
            raise ValueError("local HTML missing analyzer profile")
    if (analyzer.get("scriptorium_revision") is not None
            and type(analyzer["scriptorium_revision"]) is not str):
        raise ValueError("local HTML revision must be text or null")
    dependencies = _mapping(analyzer.get("dependencies"), "analyzer.dependencies")
    if "vocabulary_dictionary" not in dependencies:
        raise ValueError("local HTML missing dictionary dependency state")
    dictionary = dependencies["vocabulary_dictionary"]
    if dictionary is not None:
        dictionary = _mapping(dictionary, "vocabulary dictionary")
        if (type(dictionary.get("profile")) is not str or not dictionary["profile"].strip()
                or type(dictionary.get("lexeme_count")) is not int
                or dictionary["lexeme_count"] < 0
                or type(dictionary.get("normalized_lexemes_sha256")) is not str
                or len(dictionary["normalized_lexemes_sha256"]) != 64
                or any(char not in "0123456789abcdef"
                       for char in dictionary["normalized_lexemes_sha256"])):
            raise ValueError("local HTML invalid dictionary provenance")
    for metric_id, raw_row in metrics.items():
        row = _mapping(raw_row, metric_id)
        expected_status = "extension" if metric_id.startswith("scriptorium.") else "inferred"
        if row.get("compatibility_status") != expected_status:
            raise ValueError("local HTML metric evidence status changed")
        if (type(row.get("unit")) is not str or not row["unit"].strip()
                or type(row.get("definition_evidence")) is not str
                or not row["definition_evidence"].strip()):
            raise ValueError("local HTML metric unit/evidence missing")
        # Imported source-free JSON can contain plausible but false unit or
        # methodology declarations. Preserve engine-defined units/evidence for
        # every registered row before rendering values, chart labels or tables.
        # Unknown Scriptorium extension rows stay explicitly labeled extensions.
        expected = METRIC_DEFINITIONS.get(metric_id)
        if expected is not None and (
            row["unit"], row["definition_evidence"], row["compatibility_status"]
        ) != expected:
            raise ValueError(f"local HTML registered metric contract mismatch: {metric_id}")
        _format_value(row.get("value"))
        raw_count = row.get("raw_count")
        if raw_count is not None and (type(raw_count) is not int or raw_count < 0):
            raise ValueError("local HTML raw count must be nonnegative integer or null")
    if source["normalized_character_count"] != metrics["fantlab.general.characters"]["value"]:
        raise ValueError("local HTML character count conflicts with metric row")



def _render_dialogue_chart(metrics: dict[str, object]) -> str:
    """Show an honest fixed 0–100% dialogue share for a private local report.

    This is an inferred dialogue-character rate over non-whitespace characters,
    not a share of sentences, a quality score or a FantLab parity claim.
    """
    metric_id = "fantlab.dialogue.share_percent"
    row = _mapping(metrics.get(metric_id), metric_id)
    if row.get("unit") != "percent":
        raise ValueError("dialogue share chart requires a percent metric")
    raw = row.get("value")
    if raw is None:
        display = (
            '<p class="dialogue-missing" role="status">Dialogue share unavailable — '
            'not zero. No percentage bar is shown.</p>'
        )
    else:
        if type(raw) not in (int, float, Decimal):
            raise ValueError("dialogue share must be numeric or unavailable")
        share = Decimal(str(raw))
        if not share.is_finite() or not Decimal(0) <= share <= Decimal(100):
            raise ValueError("dialogue share must be a finite percentage from 0 to 100")
        visible_tick = ' data-nonzero="true"' if share > 0 else ""
        display = (
            '<div class="dialogue-track" aria-hidden="true">'
            f'<span class="dialogue-fill"{visible_tick} '
            f'style="width: {share:.2f}%"></span></div>'
            f'<p class="dialogue-value"><strong>{escape(_format_value(raw))}%</strong> '
            'of non-whitespace characters identified as dialogue. '
            'The unfilled track includes everything not identified as dialogue; '
            'it is not necessarily narration.</p>'
        )
    return (
        '<section class="dialogue-figure" aria-labelledby="dialogue-chart-heading">'
        '<h2 id="dialogue-chart-heading">Dialogue share</h2>'
        '<p>The track uses an absolute 0–100% scale, not the longest book or '
        'the longest bar as a reference. Dialogue detection is an inferred '
        'Scriptorium segmentation; this is not a FantLab parity or quality score.</p>'
        f'{display}</section>'
    )


def _render_punctuation_chart(metrics: dict[str, object]) -> str:
    """Plot observed punctuation rates without JS or a second metric engine.

    A full bar denotes the highest available rate *within this report*; it
    is not 100% of the prose and is never a FantLab parity score.
    """
    rows = _rows(metrics, ("fantlab.punctuation.",))
    data: list[tuple[str, Decimal | None, object]] = []
    for metric_id, row in rows:
        raw = row.get("value")
        if raw is None:
            rate = None
        else:
            if isinstance(raw, bool) or not isinstance(raw, (int, float, Decimal)):
                raise ValueError("punctuation rate must be numeric or unavailable")
            rate = Decimal(str(raw))
            if not rate.is_finite() or rate < 0:
                raise ValueError("punctuation rate must be nonnegative and finite")
        data.append((metric_id, rate, raw))

    maximum = max((rate for _, rate, _ in data if rate is not None), default=Decimal(0))
    items = []
    for metric_id, rate, raw in data:
        label = (
            escape(METRIC_LABELS.get(metric_id, metric_id))
            + '<span class="metric-label-ru" lang="ru">'
            + escape(METRIC_LABELS_RU[metric_id]) + "</span>"
        )
        if rate is None:
            bar = '<span class="punctuation-missing">Unavailable — not zero</span>'
        else:
            width = (rate / maximum * 100) if maximum else Decimal(0)
            # A tiny positive rate retains a visible 2px mark, never a zero label.
            nonzero = ' data-nonzero="true"' if rate > 0 else ""
            bar = (
                '<span class="punctuation-track" aria-hidden="true">'
                f'<span class="punctuation-fill"{nonzero} style="width: {width:.2f}%"></span></span>'
                f'<span class="punctuation-value">{escape(_format_value(raw))} '
                'occurrences / 1,000 words</span>'
            )
        items.append(
            f'<li class="punctuation-item" data-metric-id="{escape(metric_id, quote=True)}">'
            f'<span class="punctuation-title">{label}</span>{bar}</li>'
        )
    empty_note = (
        '<p role="status">All punctuation rates are unavailable for this input; '
        'unavailable does not mean zero.</p>'
        if not any(rate is not None for _, rate, _ in data) else ""
    )
    return (
        '<section class="punctuation-figure" aria-labelledby="punctuation-chart-heading">'
        '<h2 id="punctuation-chart-heading">Punctuation at a glance</h2>'
        '<p>Observed occurrences per 1,000 words. The longest bar marks the largest '
        'rate in this report, <strong>not</strong> a percentage or a FantLab parity '
        'score. Tiny nonzero rates retain a visible tick. The exact values and '
        'evidence statuses follow in the table.</p>'
        f'{empty_note}<ol class="punctuation-chart">{"".join(items)}</ol></section>'
    )


def _render_metric_group(name: str, rows: list[tuple[str, dict[str, object]]]) -> str:
    body = []
    for metric_id, row in rows:
        status = row.get("compatibility_status")
        if status not in ("inferred", "extension"):
            raise ValueError("local results must remain inferred or extension")
        value = row.get("value")
        raw_count = row.get("raw_count")
        raw_count_html = "—" if raw_count is None else escape(str(raw_count))
        # Human labels are presentation-only; the canonical metric ID remains
        # visibly inspectable and the machine-readable artifact is unchanged.
        human_label = METRIC_LABELS.get(metric_id, metric_id)
        russian_label = METRIC_LABELS_RU.get(metric_id)
        russian_html = (
            f'<span class="metric-label-ru" lang="ru">{escape(russian_label)}</span>'
            if russian_label is not None else ""
        )
        # Native header text keeps the nested Russian lang="ru" available
        # to assistive technology. aria-label would flatten language boundaries.
        body.append(
            "<tr>"
            f'<th scope="row" data-label="{escape(human_label, quote=True)}">'
            f'<span class="metric-label">{escape(human_label)}</span>{russian_html}'
            f'<code class="metric-id">{escape(metric_id)}</code></th>'
            f"<td>{escape(_format_value(value))}</td>"
            f"<td>{escape(_human_unit(str(row.get('unit', ''))))}</td>"
            f"<td>{escape(str(row.get('compatibility_status', 'unknown')))}</td>"
            f"<td>{raw_count_html}</td>"
            "</tr>"
        )
    label = escape(name)
    return (
        f"<section><h2>{label}</h2><div class=\"table-wrap\" tabindex=\"0\" role=\"region\" aria-label=\"{label} metrics\">"
        f"<table><caption>{label}: local metrics and evidence</caption><thead><tr><th scope=\"col\">Metric</th><th scope=\"col\">Value</th>"
        "<th scope=\"col\">Unit</th><th scope=\"col\">Status</th><th scope=\"col\">Raw count</th>"
        "</tr></thead><tbody>" + "".join(body) + "</tbody></table></div></section>"
    )


def _rows(metrics: dict[str, object], prefixes: tuple[str, ...]) -> list[tuple[str, dict[str, object]]]:
    result: list[tuple[str, dict[str, object]]] = []
    for metric_id in sorted(metrics):
        if not metric_id.startswith(prefixes):
            continue
        row = _mapping(metrics[metric_id], metric_id)
        result.append((metric_id, row))
    return result


def _format_value(value: object) -> str:
    if value is None:
        return "Unavailable"
    if isinstance(value, bool):
        raise ValueError("metric value must not be boolean")
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("metric value must be finite")
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("metric value must be finite")
        # Preserve the float's JSON round-trip decimal in human-readable output.
        # Six significant digits can hide meaningful diagnostic differences.
        return repr(value)
    raise ValueError("metric value must be numeric or null")


def _human_unit(unit: str) -> str:
    return {
        "characters/word": "characters / word",
        "characters/sentence": "characters / sentence",
        "occurrences/1000_words": "occurrences / 1,000 words",
        "unique_dictionary_words/window": "unique dictionary words / window",
    }.get(unit, unit)


def _mapping(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object")
    return value


def _nonempty_text(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("title must be non-empty")
    return stripped


def _none_if_blank(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _read_bounded_regular_file(path: Path, limit: int, label: str) -> bytes:
    """Bound local reads even if a file grows after its initial stat.

    On POSIX, O_NOFOLLOW also prevents a symlink-swap race at open time.
    O_NONBLOCK prevents a FIFO from hanging the CLI before fstat rejects it.
    """
    if path.is_symlink():
        raise LocalInputError(f"{label} must be a regular, non-symlink file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise LocalInputError(f"{label} cannot be opened as a regular file") from exc
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise LocalInputError(f"{label} must be a regular file")
        if info.st_size > limit:
            raise LocalInputError(f"{label} exceeds the {limit}-byte input limit")
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            content = handle.read(limit + 1)
    except OSError as exc:
        raise LocalInputError(f"{label} could not be read") from exc
    finally:
        if fd != -1:
            os.close(fd)
    if len(content) > limit:
        raise LocalInputError(f"{label} exceeds the {limit}-byte input limit")
    return content


def _read_bounded_stdin(limit: int) -> bytes:
    """Explicit '-' stream: bounded source, no private text echo or persistence."""
    stream = sys.stdin
    if stream is None or not hasattr(stream, "buffer"):
        raise LocalInputError("manuscript stdin requires a binary UTF-8 pipe")
    if stream.isatty():
        raise LocalInputError("manuscript stdin must be piped or redirected")
    try:
        payload = stream.buffer.read(limit + 1)
    except (OSError, ValueError) as exc:
        raise LocalInputError("manuscript stdin could not be read") from exc
    if not isinstance(payload, bytes):
        raise LocalInputError("manuscript stdin must provide bytes")
    if len(payload) > limit:
        raise LocalInputError(f"manuscript exceeds the {limit}-byte input limit")
    return payload


def _write_new(path: Path, content: str) -> None:
    _write_new_with(path, lambda handle: handle.write(content))


def _write_new_with(path: Path, write: Callable[[TextIO], object]) -> None:
    # Publish complete derived output with no replacement, including symlink targets.
    # Keep the temporary file on the same filesystem for atomic hard-link creation.
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n",
            prefix=".scriptorium-", suffix=".tmp", dir=path.parent, delete=False,
        ) as handle:
            temporary = Path(handle.name)
            write(handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze a local UTF-8 text without publishing source text.")
    parser.add_argument("text", type=Path, help="UTF-8 file path or - for private stdin")
    parser.add_argument("--format", choices=("json", "html", "csv", "markdown"), default="json")
    parser.add_argument("--title")
    parser.add_argument("--scriptorium-revision")
    parser.add_argument("--dictionary", type=Path)
    parser.add_argument("--dictionary-profile")
    parser.add_argument("--output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if (args.dictionary is None) != (args.dictionary_profile is None):
        parser.error("--dictionary and --dictionary-profile must be supplied together")

    try:
        source_bytes = (_read_bounded_stdin(MAX_ANALYSIS_BYTES) if str(args.text) == "-"
                        else _read_bounded_regular_file(args.text, MAX_ANALYSIS_BYTES, "manuscript"))
        dictionary_words = None
        if args.dictionary is not None:
            dictionary_bytes = _read_bounded_regular_file(args.dictionary, MAX_DICTIONARY_BYTES, "dictionary")
            try:
                dictionary_words = dictionary_bytes.decode("utf-8").splitlines()
            except UnicodeDecodeError as exc:
                raise LocalInputError("dictionary must be UTF-8") from exc
        artifact = build_local_analysis(
            source_bytes,
            dictionary_words=dictionary_words,
            dictionary_profile=args.dictionary_profile,
            scriptorium_revision=args.scriptorium_revision,
        )
        if args.format == "json":
            rendered = json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
        elif args.format == "html":
            rendered = render_html(artifact, title=args.title)
        elif args.format == "markdown":
            rendered = render_markdown(artifact, title=args.title)
        else:
            rendered = render_csv(artifact)
        if args.output is None:
            if args.format == "csv":
                write_csv_stdout(rendered)
            else:
                print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except LocalInputError as exc:
        parser.error(str(exc))  # This exception contains only controlled, path-free text.
    except UnicodeDecodeError:
        parser.error("manuscript must be UTF-8")
    except (OSError, ValueError, TypeError):
        parser.error("unable to analyze local inputs or create the report")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
