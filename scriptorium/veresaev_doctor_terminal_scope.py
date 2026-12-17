"""Source-free, opt-in sensitivity to the Veresaev XXII terminal paratext.

This does not qualify a body or change the accepted rendered composite.
"""
from __future__ import annotations

from hashlib import sha1, sha256
import re
import unicodedata

from .metrics import analyze_deterministic_metrics
from .veresaev_doctor_page_inventory import ANCHORS, inspect
from .veresaev_doctor_page_seams import SCAN, SECTION, COMMENT, WRAPPED, one_variant

# Independently accepted #837, issue #825 comment 7806475136.
BASELINES = {
    "with_s0_candidate": (392189, "d0e0163378d47db6a80f18887f26b8e289e2ecae18bf97dfda28cdd35e12ad60"),
    "without_s0_counterfactual": (382701, "2274fff3c7145d777971113aee60b289c07b5bc0599be1f51a628dcfa70da235"),
}
DATE = re.compile(r"[\u200e\u200f]*1895—1900 г\.[\u200e\u200f]*")
RAW_DATE = re.compile(r"1895\s*[—–-]\s*1900")


def _digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def terminal_parts(body):
    """Recognize the two bounded terminal shapes; retain prefix verbatim."""
    # Exact replay 50105979698, artifact 17139118384: the cleaned chapter
    # ends in one LRM-prefixed date, and has no asterisks anywhere.
    # An ornament visible on the source page is not necessarily in the body.
    narrative, separator, date = body.rpartition("\n")
    if (separator and narrative.endswith(".")
            and date == "\u200e1895—1900 г." and "*" not in body
            and sum(DATE.fullmatch(line) is not None
                    for line in body.split("\n")) == 1):
        return narrative, date, None
    pieces = body.rsplit("\n", 2)
    if (len(pieces) != 3 or not pieces[0] or not pieces[0].endswith(".")
            or DATE.fullmatch(pieces[1]) is None or pieces[2] != "* * *"):
        return None
    narrative, date, ornament = pieces
    return narrative, date, ornament


def observe_terminal_shape(body):
    """Bounded categorical evidence only; never output a line or its digest."""
    lines = body.split("\n")
    observations = []
    for line in lines[-4:]:
        without_format = "".join(c for c in line if unicodedata.category(c) != "Cf")
        compact = "".join(c for c in without_format if not c.isspace())
        observations.append({
            "characters": len(line),
            "whitespace": sum(c.isspace() for c in line),
            "letters": sum(c.isalpha() for c in line),
            "decimal_digits": sum(c.isdecimal() for c in line),
            "format_controls": sum(unicodedata.category(c) == "Cf" for c in line),
            "lrm": line.count("\u200e"),
            "rlm": line.count("\u200f"),
            "em_dashes": line.count("—"),
            "en_dashes": line.count("–"),
            "ascii_hyphens": line.count("-"),
            "asterisks": line.count("*"),
            "ends_period": line.endswith("."),
            "ends_period_without_format_controls": without_format.endswith("."),
            "exact_date": DATE.fullmatch(line) is not None,
            "date_digits_match": "".join(c for c in line if c.isdecimal()) == "18951900",
            "exact_ornament": line == "* * *",
            "only_three_stars_ignoring_space_and_format": compact == "***",
        })
    return {
        "line_count": len(lines),
        "exact_date_line_count": sum(DATE.fullmatch(line) is not None for line in lines),
        "exact_ornament_line_count": sum(line == "* * *" for line in lines),
        "body_asterisks": body.count("*"),
        "last_lines_in_order": observations,
        "source_text_included": False,
    }


def page_tail_evidence(raw, narrative):
    """Compare a bounded literal suffix and date, not the historical renderer."""
    scope = inspect(345, raw)
    if (scope["marker_status"] != "MATCH"
            or scope["variant_status"] != "LITERAL_CANDIDATE"):
        raise ValueError("PAGE_SCOPE")
    wrapper = WRAPPED.fullmatch(raw)
    scoped = COMMENT.sub("", wrapper[1])
    blocks = [p.strip() for p in SECTION.split(scoped)[::3] if p.strip()]
    if len(blocks) != 1 or not one_variant(blocks[0]):
        raise ValueError("PAGE_VARIANT")
    block = blocks[0]
    depth, pipes = 0, []
    for token in re.finditer(r"\{\{|\}\}|\|", block):
        if token.group() == "{{":
            depth += 1
        elif token.group() == "}}":
            depth -= 1
        elif depth == 1:
            pipes.append(token.start())
    if len(pipes) != 2 or pipes[0] != len("{{ВАР"):
        raise ValueError("PAGE_VARIANT_ARGUMENTS")
    first, second = pipes
    branches = (block[first + 1:second], block[second + 1:-2])
    compact = lambda value: re.sub(r"\s+", "", value)
    suffix = compact(narrative)[-64:]
    modern = compact(branches[1])
    at = modern.find(suffix) if len(suffix) == 64 else -1
    unique = at >= 0 and modern.find(suffix, at + 1) < 0
    dates = list(RAW_DATE.finditer(modern))
    ordered = unique and len(dates) == 1 and at + len(suffix) <= dates[0].start()
    return {
        "literal_date_occurrences_by_branch": [len(RAW_DATE.findall(b)) for b in branches],
        "literal_asterisk_counts_by_branch": [b.count("*") for b in branches],
        "modern_suffix_nonspace_characters": len(suffix),
        "modern_suffix_unique_before_date": bool(ordered),
        "modern_suffix_to_date_gap_nonspace": (
            dates[0].start() - at - len(suffix) if ordered else None),
        "comparison": "WHITESPACE_ONLY_LITERAL_64_CHARACTER_SUFFIX",
        "full_page_render_equivalence": "NOT_RUN",
    }


def _measure(text):
    analysis = analyze_deterministic_metrics(text)
    return {
        "raw_sha256": _digest(text),
        "raw_characters": len(text),
        "normalized_sha256": analysis["normalized_sha256"],
        "profiles": analysis["profiles"],
        "metric_contract_id": analysis["metric_contract_id"],
        "metrics": analysis["metrics"],
    }


def sensitivity(prefix, body):
    parts = terminal_parts(body)
    if parts is None:
        return None
    narrative, date, ornament = parts
    candidates = {
        "baseline": prefix + body,
        "without_ornament": prefix + narrative + "\n" + date,
        "without_date_and_ornament": prefix + narrative,
    }
    measures = {key: _measure(value) for key, value in candidates.items()}
    for key, row in measures.items():
        baseline = measures["baseline"]["metrics"]
        row["delta_from_baseline"] = {
            field: {
                "value": metric["value"] - baseline[field]["value"]
                if metric["value"] is not None and baseline[field]["value"] is not None else None,
                **({"raw_count": metric["raw_count"] - baseline[field]["raw_count"]}
                   if "raw_count" in metric else {}),
            }
            for field, metric in row["metrics"].items()
        }
    return {
        "date_line_characters": len(date),
        "ornament_line_characters": len(ornament) if ornament is not None else 0,
        "ornament_status": ("PRESENT_IN_CLEANED_CHAPTER" if ornament is not None
                            else "ABSENT_IN_CLEANED_CHAPTER"),
        "removed_separator_characters": 2 if ornament is not None else 1,
        "scopes": measures,
    }


def terminal_diagnostic(selected, baseline, *, pinned_fetcher):
    """Only compare the accepted whole composite and exact source-bound Page."""
    report = {
        "schema": "scriptorium-veresaev-terminal-sensitivity-v1",
        "status": "BASELINE_DRIFT",
        "source_text_included": False,
        "literary_body": "NOT_VERIFIED",
        "qualified_character_threshold": "NOT_RUN",
        "corpus_admitted": False,
        "fantlab_input_identity": "UNKNOWN",
        "page_evidence": None,
        "tail_shape_observation": None,
        "sensitivity": None,
    }
    if len(selected) != 23:
        return report
    for key, (length, digest) in BASELINES.items():
        actual = baseline.get(key, {})
        if (actual.get("characters_including_spaces") != length
                or actual.get("sha256") != digest):
            return report
    joined = "\n\n".join(selected)
    if (len(joined), _digest(joined)) != BASELINES["with_s0_candidate"]:
        return report
    report["status"] = "TAIL_SHAPE_NOT_ESTABLISHED"
    parts = terminal_parts(selected[-1])
    if parts is None:
        report["tail_shape_observation"] = observe_terminal_shape(selected[-1])
        return report
    pid, rid, stamp, digest = ANCHORS[345]
    pin = dict(physical_page=345, title=f"Страница:{SCAN}/345", page_id=pid,
               revision_id=rid, revision_timestamp=stamp, mediawiki_sha1=digest)
    report["status"] = "PAGE_FETCH_REFUSED"
    if pinned_fetcher is None:
        return report
    try:
        sources = pinned_fetcher([pin])
    except Exception:
        return report
    report["status"] = "PAGE_DIGEST_REFUSED"
    if set(sources) != {pin["title"]}:
        return report
    raw = sources[pin["title"]]
    if not isinstance(raw, str) or sha1(raw.encode("utf-8")).hexdigest() != digest:
        return report
    report["status"] = "PAGE_SCOPE_REFUSED"
    try:
        evidence = page_tail_evidence(raw, parts[0])
    except ValueError:
        return report
    report["page_evidence"] = {**pin, **evidence}
    if not evidence["modern_suffix_unique_before_date"]:
        report["status"] = "PAGE_SUFFIX_NOT_ESTABLISHED"
        return report
    report["status"] = "REVIEW_ONLY_TERMINAL_SENSITIVITY"
    report["sensitivity"] = sensitivity("\n\n".join(selected[:-1]) + "\n\n", selected[-1])
    return report
