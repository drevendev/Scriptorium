"""Accessible, strictly source-free offline HTML view of private tag curation.

The input is a versioned *derived* report, not book text. This renderer never
publishes anything and never upgrades curator claims into verified rights.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction
from html import escape
from hashlib import sha256
from importlib.resources import files
import json
from math import ceil, floor, hypot, isfinite, sqrt
import re

from .tag_profile import (FEATURES, VERSION, CORRECTED_VERSION, CURRENT_VERSION, _ID, _url,
                          _valid_profile_ids, _measurement_values, _summarize_metric)
from .reader_profile_correction import ANNA_EVIDENCE
from .reader_profile_snapshot import EXPANDED_BLOB, correct_snapshot
from .reader_snapshot import LEGACY_BLOB, git_blob, packaged_expanded_snapshot
from .reader_current_snapshot import RECEIPT_BLOB, RECEIPT_URL, refresh_anna_snapshot

_SHA = re.compile(r"[0-9a-f]{64}\Z")
_BOUNDARY = {
    "class": "private_curator_declared_descriptive_extension",
    "public_release_ready": False,
    "rights_independently_verified": False,
    "fantlab_parity": False,
    "m2_source_matched": 0,
    "no_source_text": True,
}
_AGGREGATION = "unweighted per independently observed edition; population dispersion across works only"
# The builder rounds mean and population SD to 6 places, but keeps raw extrema.
_STAT_ROUND_TOL = 0.5e-6 + 1e-12
_REPORT_FIELDS = {"schema_version", "taxonomy_version", "source_snapshot_sha256",
                  "source_metric_profiles", "aggregation", "scientific_boundary", "tags"}
_CORRECTED_FIELDS = {"source_snapshot_git_blob_sha1", "corrected_snapshot_git_blob_sha1",
                     "profile_correction_evidence_url"}
_CURRENT_FIELDS = {"source_snapshot_git_blob_sha1", "current_snapshot_git_blob_sha1",
                   "profile_correction_evidence_url", "anna_current_receipt_git_blob_sha1",
                   "anna_current_receipt_url"}
_TAG_FIELDS = {"tag_id", "label", "confirmed_work_count", "sample_warning", "works", "metrics"}
_WORK_FIELDS = {"key", "candidate_id", "edition_id", "source_sha256", "rights_basis",
                "rights_evidence_url", "tag_authority", "tag_evidence_url"}
_METRIC_FIELDS = {"id", "unit", "observed_count", "missing_count", "mean_per_work",
                  "population_stddev_between_works", "minimum", "maximum"}
_LABELS = {
    "fantlab.general.mean_word_length_chars": "Mean word length",
    "fantlab.general.mean_sentence_length_chars": "Mean sentence length",
    "fantlab.dialogue.share_percent": "Dialogue share",
    "fantlab.punctuation.comma.per_1000_words": "Comma frequency",
    "fantlab.punctuation.dash.per_1000_words": "Dash frequency",
}


def _esc(value: object) -> str:
    return escape("NOT_RUN" if value is None else str(value), quote=True)


def _number(value: object, *, minimum: float = 0, maximum: float | None = None) -> bool:
    return (type(value) in (int, float) and isfinite(value) and value >= minimum
            and (maximum is None or value <= maximum))


def _joint_dispersion_bounds(n: int, low: float, high: float, mean: float) -> tuple[float, float]:
    """Conditional SD extrema over the feasible rounded-mean interval."""
    width = high - low
    if width == 0:
        return 0.0, 0.0
    half = width / 2
    distance = abs(mean - (low + half))
    near = min(half, max(0, distance - _STAT_ROUND_TOL))
    lower = hypot(width / sqrt(2 * n), sqrt(2 / (n - 2)) * near)

    # At a fixed normalized mean q, one observation is 0 and one is 1.
    # Convexity puts all remaining observations at endpoints except at
    # most one fractional residual. Use rational arithmetic for boundaries.
    span = Fraction(high) - Fraction(low)
    center = (Fraction(mean) - Fraction(low)) / span
    tolerance = Fraction(_STAT_ROUND_TOL) / span
    q_min, q_max = Fraction(1, n), Fraction(n - 1, n)
    left = min(q_max, max(q_min, center - tolerance))
    right = min(q_max, max(q_min, center + tolerance))

    def variance(q: Fraction) -> Fraction:
        residual = n * q - 1
        k = floor(residual)
        f = residual - k
        return (1 + k + f * f) / n - q * q

    # On each residual-integer cell variance is convex in q, so the
    # maximum is at an interval endpoint or an integer residual. At
    # integer residuals it is q*(1-q), maximized nearest q=1/2.
    candidates = [left, right]
    first, last = ceil(n * left - 1), floor(n * right - 1)
    if first <= last:
        nearest = min(last, max(first, round(Fraction(n, 2) - 1)))
        candidates.append(Fraction(nearest + 1, n))
    upper = width * sqrt(max(variance(q) for q in candidates))
    return lower, upper


def _corrected_replay_books(report: dict, anna_receipt: bytes | None = None) -> dict:
    """Load pinned measurements; this does not authenticate curator assertions."""
    source = report["source_snapshot_git_blob_sha1"]
    if source == LEGACY_BLOB:
        raw = files("scriptorium").joinpath("data", "evidence-snapshot.json").read_bytes()
    else:
        raw = packaged_expanded_snapshot()
    current = report["schema_version"] == CURRENT_VERSION
    if current and anna_receipt is None:
        raise ValueError("current tag replay requires exact Anna receipt")
    corrected = refresh_anna_snapshot(raw, anna_receipt) if current else correct_snapshot(raw)
    digest_field = "current_snapshot_git_blob_sha1" if current else "corrected_snapshot_git_blob_sha1"
    if (git_blob(raw) != source
            or git_blob(corrected) != report[digest_field]
            or sha256(corrected).hexdigest() != report["source_snapshot_sha256"]):
        raise ValueError("corrected replay snapshot digest mismatch")
    books = {book["key"]: book for book in json.loads(corrected)["books"]
             if "profiles" in book}
    profiles = report["source_metric_profiles"]
    if profiles is not None and not any(book["profiles"] == profiles for book in books.values()):
        raise ValueError("unknown corrected replay profile")
    return books


def _validated(report: dict, *, anna_receipt: bytes | None = None) -> list[dict]:
    if type(report) is not dict or report.get("schema_version") not in (VERSION, CORRECTED_VERSION, CURRENT_VERSION):
        raise ValueError("unsupported tag profile schema")
    current = report["schema_version"] == CURRENT_VERSION
    corrected = report["schema_version"] == CORRECTED_VERSION
    if (anna_receipt is not None) != current:
        raise ValueError("exact Anna receipt required only for current tag reports")
    fields = _CURRENT_FIELDS if current else _CORRECTED_FIELDS if corrected else set()
    if set(report) != (_REPORT_FIELDS | fields):
        raise ValueError("unsupported tag profile schema")
    if corrected and (report["source_snapshot_git_blob_sha1"] not in (LEGACY_BLOB, EXPANDED_BLOB)
                      or type(report["corrected_snapshot_git_blob_sha1"]) is not str
                      or not re.fullmatch(r"[0-9a-f]{40}", report["corrected_snapshot_git_blob_sha1"])
                      or report["profile_correction_evidence_url"] != ANNA_EVIDENCE):
        raise ValueError("invalid corrected snapshot provenance")
    if current and (report["source_snapshot_git_blob_sha1"] not in (LEGACY_BLOB, EXPANDED_BLOB)
                    or type(report["current_snapshot_git_blob_sha1"]) is not str
                    or not re.fullmatch(r"[0-9a-f]{40}", report["current_snapshot_git_blob_sha1"])
                    or report["profile_correction_evidence_url"] != ANNA_EVIDENCE
                    or report["anna_current_receipt_git_blob_sha1"] != RECEIPT_BLOB
                    or report["anna_current_receipt_url"] != RECEIPT_URL):
        raise ValueError("invalid current snapshot provenance")
    if report["aggregation"] != _AGGREGATION:
        raise ValueError("unknown tag aggregation method")
    profiles = report["source_metric_profiles"]
    if profiles is not None and not _valid_profile_ids(profiles):
        raise ValueError("invalid source metric profiles")
    boundary = report.get("scientific_boundary")
    if (type(boundary) is not dict or set(boundary) != set(_BOUNDARY)
            or any(type(boundary[k]) is not type(v) or boundary[k] != v
                   for k, v in _BOUNDARY.items())):
        raise ValueError("private scientific/publication boundary must be preserved")
    if type(report.get("source_snapshot_sha256")) is not str or not _SHA.fullmatch(report["source_snapshot_sha256"]):
        raise ValueError("invalid source snapshot identity")
    corrected_books = _corrected_replay_books(report, anna_receipt) if corrected or current else None
    if type(report.get("taxonomy_version")) is not str or not _ID.fullmatch(report["taxonomy_version"]):
        raise ValueError("missing taxonomy identity")
    tags = report.get("tags")
    if type(tags) is not list or not tags:
        raise ValueError("missing curated tag summaries")
    seen_tags = set()
    # A confirmed edition may belong to multiple tags, but its source and
    # curator-declared rights must agree throughout the same snapshot.
    edition_bindings = {field: {} for field in ("key", "candidate_id", "source_sha256")}
    for tag in tags:
        if (type(tag) is not dict or set(tag) != _TAG_FIELDS
                or type(tag.get("tag_id")) is not str or not _ID.fullmatch(tag["tag_id"])
                or tag["tag_id"] in seen_tags):
            raise ValueError("invalid/duplicate tag")
        seen_tags.add(tag["tag_id"])
        if type(tag.get("label")) is not str or not tag["label"].strip():
            raise ValueError("invalid tag label")
        works = tag.get("works")
        count = tag.get("confirmed_work_count")
        if type(works) is not list or type(count) is not int or len(works) != count:
            raise ValueError("invalid confirmed-work count")
        warning = "NO_CONFIRMED_WORKS" if count == 0 else "SINGLE_WORK" if count == 1 else "DESCRIPTIVE_ONLY"
        if tag.get("sample_warning") != warning:
            raise ValueError("inconsistent sample warning")
        seen_keys, seen_sources, seen_candidates = set(), set(), set()
        corrected_observations = []
        for work in works:
            if (type(work) is not dict or set(work) != _WORK_FIELDS
                    or any(type(work.get(k)) is not str or not work[k]
                           for k in _WORK_FIELDS)):
                raise ValueError("invalid edition provenance")
            if _SHA.fullmatch(work["source_sha256"]) is None:
                raise ValueError("invalid edition hash")
            if corrected_books is not None:
                book = corrected_books.get(work["key"])
                if (book is None or book["profiles"] != profiles
                        or any(book.get(field) != work[field] for field in
                               ("candidate_id", "edition_id", "source_sha256"))):
                    raise ValueError("corrected replay edition/profile mismatch")
                measurements, _ = _measurement_values(book)
                corrected_observations.append(measurements)
            if (work["key"] in seen_keys or work["source_sha256"] in seen_sources
                    or work["candidate_id"] in seen_candidates):
                raise ValueError("duplicate edition/work provenance")
            seen_keys.add(work["key"])
            seen_sources.add(work["source_sha256"])
            seen_candidates.add(work["candidate_id"])
            if work["rights_basis"] not in ("public_domain", "open_license", "explicit_permission"):
                raise ValueError("invalid edition rights basis")
            if work["tag_authority"] not in ("human_curator", "documented_source"):
                raise ValueError("invalid tag authority")
            _url(work["rights_evidence_url"])
            _url(work["tag_evidence_url"])
            identity = tuple(work[field] for field in (
                "key", "candidate_id", "edition_id", "source_sha256",
                "rights_basis", "rights_evidence_url",
            ))
            for field, bindings in edition_bindings.items():
                if bindings.setdefault(work[field], identity) != identity:
                    raise ValueError("inconsistent cross-tag edition provenance")
        metrics = tag.get("metrics")
        if type(metrics) is not list or len(metrics) != len(FEATURES):
            raise ValueError("invalid metric coverage")
        seen_metrics = set()
        for row in metrics:
            if (type(row) is not dict or set(row) != _METRIC_FIELDS
                    or row.get("id") not in FEATURES or row["id"] in seen_metrics):
                raise ValueError("unknown/duplicate tag metric")
            key = row["id"]
            seen_metrics.add(key)
            if row.get("unit") != FEATURES[key]:
                raise ValueError("mismatched metric unit")
            observed, missing = row.get("observed_count"), row.get("missing_count")
            if type(observed) is not int or type(missing) is not int or observed < 0 or missing < 0 or observed + missing != count:
                raise ValueError("inconsistent missingness")
            maximum = 100 if FEATURES[key] == "%" else None
            vals = [row.get("mean_per_work"), row.get("minimum"), row.get("maximum")]
            std = row.get("population_stddev_between_works")
            if observed == 0:
                if any(v is not None for v in vals) or std is not None:
                    raise ValueError("unobserved metric cannot have numeric values")
            else:
                if not all(_number(v, maximum=maximum) for v in vals):
                    raise ValueError("invalid observed metric range")
                mean, low, high = vals
                width = high - low
                # Every observed group includes the extrema; the builder rounds
                # its mean/SD to 6 decimals and preserves unrounded min/max.
                mean_low = low + width / observed
                mean_high = high - width / observed
                if not mean_low - _STAT_ROUND_TOL <= mean <= mean_high + _STAT_ROUND_TOL:
                    raise ValueError("inconsistent observed mean and range")
                if observed == 1:
                    if std is not None or low != high:
                        raise ValueError("inconsistent single-observation statistics")
                else:
                    # Pop. SD for n observations containing both extrema must
                    # lie within [range/sqrt(2n), range/2], after rounding.
                    if (not _number(std)
                            or std < width / sqrt(2 * observed) - _STAT_ROUND_TOL
                            or std > width / 2 + _STAT_ROUND_TOL):
                        raise ValueError("impossible population dispersion for observed range")
                    if observed >= 3:
                        lower, upper = _joint_dispersion_bounds(observed, low, high, mean)
                        if not lower - _STAT_ROUND_TOL <= std <= upper + _STAT_ROUND_TOL:
                            raise ValueError("impossible population dispersion for observed mean and range")
            if corrected_books is not None:
                expected = _summarize_metric(key, FEATURES[key],
                                             [values[key] for values in corrected_observations],
                                             count)
                if row != expected:
                    raise ValueError("corrected replay metric mismatch")
        if seen_metrics != set(FEATURES):
            raise ValueError("missing tag metrics")
    if any(tag["confirmed_work_count"] for tag in tags) and profiles is None:
        raise ValueError("missing source metric profiles for confirmed works")
    return tags



def _membership_overview(tags: list[dict]) -> str:
    """Show overlapping cohorts without pretending they are independent samples."""
    membership = Counter(work["key"] for tag in tags for work in tag["works"])
    total = sum(membership.values())
    shared = sum(count > 1 for count in membership.values())
    parts = [
        '<section class="membership" aria-labelledby="membership-title">',
        '<h3 id="membership-title">Edition membership and overlap</h3>',
        f'<p>Distinct confirmed editions: <strong>{len(membership)}</strong>. '
        f'Total tag memberships: <strong>{total}</strong>. '
        f'Editions in multiple tags: <strong>{shared}</strong>.</p>',
        '<p>Tags may share editions. Their means are descriptive, not independent '
        'samples or evidence of a tag effect. Counts below describe confirmed '
        'membership, not metric-specific observed samples.</p>',
        '<ul class="membership-list">',
    ]
    for tag in tags:
        count = tag["confirmed_work_count"]
        overlap = sum(membership[work["key"]] > 1 for work in tag["works"])
        parts.append(f'<li><strong>{_esc(tag["label"])}</strong> '
                     f'(<code>{_esc(tag["tag_id"])}</code>): {overlap} of {count} '
                     'confirmed editions also in another tag.</li>')
    return "\n".join(parts + ['</ul></section>'])


def _chart_overview(tags: list[dict]) -> str:
    """Compare like-unit tag means; absent observations are visibly unplotted."""
    parts = ['<section class="overview" aria-labelledby="overview-title">',
             '<h2 id="overview-title">Compare curated tags</h2>',
             '<p>Five separate metric scales. Bars show only observed, unweighted tag means; '
             'labels, sample counts and the tables below provide the accessible numeric alternative. '
             'These are curator-declared descriptive extensions, not verified public profiles.</p>']
    parts.append(_membership_overview(tags))
    for index, (metric, unit) in enumerate(FEATURES.items(), 1):
        rows = [(tag, next(row for row in tag["metrics"] if row["id"] == metric)) for tag in tags]
        observed = [row["mean_per_work"] for _, row in rows if row["mean_per_work"] is not None]
        parts.append(f'<section class="metric-chart" aria-labelledby="chart-{index}">'
                     f'<h3 id="chart-{index}">{_esc(_LABELS[metric])}</h3>')
        if not observed:
            parts.append('<p class="no-data">NOT_RUN for every tag: no measured editions for this metric.</p></section>')
            continue
        if unit == "%":
            ceiling = 100.0
            scale = "Fixed domain 0–100 %"
        elif max(observed) > 0:
            ceiling = max(observed)
            scale = f"Domain 0–{_esc(ceiling)} {_esc(unit)}; upper bound is the highest observed tag mean"
        else:
            ceiling = 1.0
            scale = f"Display-only domain 0–1 {_esc(unit)}; all observed means are zero"
        parts.append(f'<p class="chart-scale">{scale}. Different metrics use different units/scales.</p>'
                     '<ul class="bar-list">')
        for tag, row in rows:
            label = _esc(tag["label"])
            value = row["mean_per_work"]
            if value is None:
                parts.append(f'<li><div class="bar-line"><strong>{label}</strong>'
                             f'<span>NOT_RUN · {row["observed_count"]} observed / '
                             f'{row["missing_count"]} missing</span></div></li>')
            else:
                width = min(100.0, 100.0 * value / ceiling)
                parts.append(f'<li><div class="bar-line"><strong>{label}</strong>'
                             f'<span>{_esc(value)} {_esc(unit)} · {row["observed_count"]} observed / '
                             f'{row["missing_count"]} missing</span></div>'
                             f'<div class="bar-track" aria-hidden="true">'
                             f'<span class="bar-fill" style="width:{width:.2f}%"></span></div></li>')
        parts.append('</ul></section>')
    return "\n".join(parts + ['</section>'])


def render_tag_profiles_html(report: dict, *, anna_receipt: bytes | None = None) -> str:
    """Make a self-contained print-friendly research report with no manuscript prose."""
    tags = _validated(report, anna_receipt=anna_receipt)
    content = []
    if report["schema_version"] == CORRECTED_VERSION:
        profiles = report["source_metric_profiles"]
        profile_text = "; ".join(f"{key}: {value}" for key, value in sorted(profiles.items())) if profiles else "NOT_RUN"
        content.append('<p class="intro"><strong>Corrected profile preview v2.</strong> '
                       'One compatible analysis profile per report; historical Anna observations '
                       'are not relabelled as current measurements. Profile: <code>'
                       + _esc(profile_text) + '</code>. Original snapshot Git blob: <code>'
                       + _esc(report["source_snapshot_git_blob_sha1"]) + '</code>. Corrected snapshot Git blob: <code>'
                       + _esc(report["corrected_snapshot_git_blob_sha1"]) + '</code>. Correction evidence: <code>'
                       + _esc(report["profile_correction_evidence_url"]) + '</code>.</p>')
    if report["schema_version"] == CURRENT_VERSION:
        profiles = report["source_metric_profiles"]
        profile_text = "; ".join(f"{key}: {value}" for key, value in sorted(profiles.items())) if profiles else "NOT_RUN"
        content.append('<p class="intro"><strong>Current profile preview v3.</strong> '
                       'Anna uses the independently reviewed current replay; private curation only. Profile: <code>'
                       + _esc(profile_text) + '</code>. Original snapshot Git blob: <code>'
                       + _esc(report["source_snapshot_git_blob_sha1"]) + '</code>. Current snapshot Git blob: <code>'
                       + _esc(report["current_snapshot_git_blob_sha1"]) + '</code>. Correction evidence: <code>'
                       + _esc(report["profile_correction_evidence_url"]) + '</code>. Anna receipt Git blob: <code>'
                       + _esc(report["anna_current_receipt_git_blob_sha1"]) + '</code>. Receipt: <code>'
                       + _esc(report["anna_current_receipt_url"]) + '</code>.</p>')
    content.append(_chart_overview(tags))
    for tag in tags:
        count = tag["confirmed_work_count"]
        content.append('<section class="tag" aria-label="Tag profile">')
        content.append(f'<h2>{_esc(tag["label"])} <small>({_esc(tag["tag_id"])})</small></h2>')
        content.append(f'<p class="size">Confirmed curated editions: <strong>{count}</strong>. '
                       f'Sample: <strong>{_esc(tag["sample_warning"])}</strong>.</p>')
        if count == 0:
            content.append('<p class="caution">No confirmed editions. All measurements are NOT_RUN, not zero.</p>')
        elif count == 1:
            content.append('<p class="caution">One edition: between-work dispersion is NOT_RUN.</p>')
        content.append('<div class="scroll" tabindex="0" role="region" aria-label="Tag numeric metrics; scroll horizontally if needed">'
                       '<table><caption>Five descriptive measurements; unweighted across observed editions</caption>'
                       '<thead><tr><th scope="col">Metric</th><th scope="col">Mean</th>'
                       '<th scope="col">Between-work SD</th><th scope="col">Range</th>'
                       '<th scope="col">Observed / missing</th><th scope="col">Unit</th></tr></thead><tbody>')
        by_id = {row["id"]: row for row in tag["metrics"]}
        for metric in FEATURES:
            row = by_id[metric]
            low, high = row["minimum"], row["maximum"]
            span = "NOT_RUN" if low is None else f"{low}–{high}"
            content.append('<tr>'
                           f'<th scope="row">{_esc(_LABELS[metric])}</th>'
                           f'<td>{_esc(row["mean_per_work"])}</td>'
                           f'<td>{_esc(row["population_stddev_between_works"])}</td>'
                           f'<td>{_esc(span)}</td>'
                           f'<td>{row["observed_count"]} / {row["missing_count"]}</td>'
                           f'<td>{_esc(FEATURES[metric])}</td></tr>')
        content.append('</tbody></table></div>')
        if count:
            content.append('<h3>Curator-declared evidence (not independently verified)</h3><ul class="evidence">')
            for work in tag["works"]:
                content.append('<li>'
                               f'Edition <code>{_esc(work["edition_id"])}</code>; '
                               f'work <code>{_esc(work["candidate_id"])}</code>; '
                               f'SHA-256 <code>{_esc(work["source_sha256"])}</code>. '
                               f'Rights claim: {_esc(work["rights_basis"])} '
                               f'({_esc(work["rights_evidence_url"])}). '
                               f'Tag: {_esc(work["tag_authority"])} '
                               f'({_esc(work["tag_evidence_url"])}).</li>')
            content.append('</ul>')
        content.append('</section>')
    return '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium · Private tag profiles</title>
<style>
:root{color-scheme:light;background:#faf7f0;color:#202c29;font-family:Georgia,'Times New Roman',serif}
*{box-sizing:border-box}body{margin:0}main{max-width:66rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2{line-height:1.15}h1{font-size:clamp(1.85rem,5vw,3rem)}h2{font-size:1.45rem}small{font-size:.75em;font-weight:normal}
.intro,.size{line-height:1.65}.intro{overflow-wrap:anywhere}.caution{padding:.7rem 1rem;border-left:4px solid #9d662a;background:#f4e8d2}
.overview{margin:2rem 0;padding:1.25rem;background:#eaf2ec;border:1px solid #aebcb6;border-radius:.6rem}
.membership{line-height:1.5;overflow-wrap:anywhere}.membership-list{padding-left:1.25rem}.membership-list li{margin:.35rem 0}
.metric-chart{margin:1.5rem 0;padding:1rem;background:white;border:1px solid #bdccc4;border-radius:.4rem}
.metric-chart h3{margin:.2rem 0}.chart-scale{font-size:.91rem;line-height:1.5}
.bar-list{list-style:none;margin:0;padding:0}.bar-list li{margin:.9rem 0}
.bar-line{display:flex;justify-content:space-between;align-items:baseline;gap:.5rem;flex-wrap:wrap;overflow-wrap:anywhere}
.bar-track{height:.65rem;margin-top:.3rem;border-radius:.25rem;background:#e2ede8;overflow:hidden}
.bar-fill{display:block;height:100%;background:#156f61}
.tag{margin:2rem 0;padding:1.25rem;background:white;border:1px solid #aebcb6;border-radius:.6rem}
.scroll{max-width:100%;overflow-x:auto} .scroll:focus-visible{outline:3px solid #156f61;outline-offset:2px}
table{border-collapse:collapse;width:100%;min-width:42rem;font-size:.96rem}caption{text-align:left;padding:.8rem 0}
th,td{text-align:left;padding:.6rem .55rem;border-bottom:1px solid #a5b5b0;vertical-align:top}
thead{background:#e2ede8}tbody tr:nth-child(even){background:#f0f5f2}
.evidence{padding-left:1.2rem;line-height:1.6}.evidence li{margin:.8rem 0;overflow-wrap:anywhere}
code{font-size:.87em}footer{margin-top:2rem;border-top:1px solid #aebcb6;padding-top:1rem}
@media(max-width:40rem){.overview,.tag{padding:.8rem}.metric-chart{padding:.75rem}table{font-size:.86rem}}
@media print{*{background:white!important;color:black!important}main{padding:0}.overview,.metric-chart,.tag{break-inside:avoid;border:1px solid #777}.bar-fill{background:#333!important}.bar-track{border:1px solid #777}.scroll{overflow:visible}table{min-width:0;font-size:9pt}.caution{border:1px solid #777}}
</style></head><body><main>
<h1>Private curated tag profiles</h1>
<p class="intro"><strong>Descriptive extension only.</strong> This is an offline, source-free report for curator review, not a public Reader release, a verified rights clearance, an author fingerprint or FantLab parity. Edition and tag evidence is curator-declared. M2: 0/5.</p>
<p class="intro">Taxonomy: <code>''' + _esc(report["taxonomy_version"]) + '''</code>. Derived snapshot SHA-256: <code>''' + _esc(report["source_snapshot_sha256"]) + '''</code>. Values are unweighted means across measured editions; absent evidence is <strong>NOT_RUN</strong>, never zero.</p>
''' + "\n".join(content) + '''
<footer>Local report only · no scripts, network assets, manuscript text or automatic publication.</footer>
</main></body></html>
'''
