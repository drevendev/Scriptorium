"""Fixed-denominator sensitivity of retained, source-unmatched punctuation rates."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
from hashlib import sha1
from importlib.resources import files
import json
import math
from pathlib import Path

SCHEMA = "scriptorium-punctuation-denominator-diagnostic-v1"
PREFIX = "fantlab.punctuation."
MARKS = (
    "colon", "comma", "dash", "ellipsis", "exclamation", "exclamation_ellipsis",
    "parentheses", "period", "question", "question_ellipsis", "question_exclamation",
    "quote", "semicolon", "triple_exclamation",
)
# Existing reviewed source-free evidence, not three new source acquisitions.
WITNESSES = (
    ("anna", "Анна Каренина", "assets/anna-current-profile-diagnostic.json",
     "7a6c6fd90f90be42465638017ab4872a54029463",
     "https://fantlab.ru/work270306/lp", "2022-09-19"),
    ("samgin", "Жизнь Клима Самгина (с заметками)", "assets/klim-samgin-diagnostic.json",
     "84ee5248c88b62c9b63474eb58d208819bc8a2fd",
     "https://fantlab.ru/work427585/lp", "2022-09-19"),
    ("waves", "Бегущая по волнам", "corpus/candidates/diagnostics/grin-running-on-waves-ru.json",
     "811d408e576c2f59809f5ba13ae638fed7950428",
     "https://fantlab.ru/work27344/lp", "2022-09-18"),
)
# Separately observed public display values, 2026-12-29. The old diagnostic
# receipts remain untouched; their missing reference rows are not zeroes.
# Rates are in MARKS order, preserved to the displayed two decimals.
ADDITIONAL_REFERENCES = {
    "silver": (
        "Серебряный голубь", "corpus/candidates/diagnostics/bely-silver-dove-ru.json",
        "88bfe95435be1b72703de65d314c6926b5f83a60",
        "https://fantlab.ru/work293515/lp", "2022-09-19", 83369,
        "28.34 139.52 26.30 10.38 6.26 1.33 1.78 20.64 5.97 0.94 0.04 10.12 39.87 0.00",
    ),
    "karamazov": (
        "Братья Карамазовы", "corpus/candidates/diagnostics/dostoevsky-brothers-karamazov-ru.json",
        "21cacd2d77575377b0d5e64d998cfd2687abc453",
        "https://fantlab.ru/work168951/lp", "2022-09-18", 281507,
        "6.99 156.79 18.87 6.56 10.57 0.38 1.06 50.03 10.06 0.09 0.00 13.40 2.05 0.00",
    ),
    "resurrection": (
        "Воскресение", "corpus/candidates/diagnostics/tolstoy-resurrection-ru.retained.json",
        "0cc4d3d96fa3573ef7714ce3655a3120853fba16",
        "https://fantlab.ru/work296603/lp", "2022-09-19", 126457,
        "3.55 160.71 24.64 1.58 2.06 0.04 0.55 64.80 7.11 0.07 0.01 6.14 2.22 0.00",
    ),
}
REFERENCE_OBSERVED_DATE = "2026-12-29"

# The older Hyperboloid retained CI schema differs from ADDITIONAL_REFERENCES.
# Producing head 1b6f3867e407806102d4acd8758c5b2df4c89229 binds punctuation-v2,
# text-v1 and metrics-v4; raw and normalized body hashes are identical.
HYPERBOLOID_PATH = "corpus/candidates/diagnostics/tolstoy-hyperboloid-garin-wikisource-ru.retained.json"
HYPERBOLOID_BLOB = "c1278e87b08b6668073ef732f4841bf96d06cfe0"
HYPERBOLOID_BODY = "a01c5eadef53b2437eff3abe6052bb7f7bf6f95737641558343363628da7f513"
HYPERBOLOID_URL = "https://fantlab.ru/work44824/lp"
HYPERBOLOID_RATES = "8.16 130.54 27.10 16.14 2.76 0.81 2.18 85.15 8.12 0.67 0.00 13.02 0.33 0.00"

NOTE = (
    "Source-unmatched diagnostic only. Keep the Scriptorium punctuation event count "
    "fixed and replace only the word denominator with FantLab's displayed word count. "
    "This counterfactual does not estimate actual FantLab event counts, validate its "
    "denominator, identify an edition, recover its rules, or establish parity. "
    "No punctuation policy is selected by numerical closeness."
)


def _six(value: Fraction) -> str:
    with localcontext() as ctx:
        ctx.prec = 50
        ctx.rounding = ROUND_HALF_EVEN
        result = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal("0.000001"))
    return format(abs(result) if not result else result, ".6f")


def _positive_words(value: object) -> int:
    if type(value) not in (str, int):
        raise ValueError("word count must be an integer")
    if type(value) is str and (not value.isascii() or not value.isdecimal()):
        raise ValueError("word count must be an unsigned integer")
    count = int(value)
    if not 0 < count <= 32 * 1024 * 1024:
        raise ValueError("invalid word denominator")
    return count


def _rate_row(mark: str, actual: object, reference: object,
              native_words: int, displayed_words: int) -> dict:
    if type(actual) not in (int, float) or not math.isfinite(actual) or actual < 0:
        raise ValueError("invalid Scriptorium punctuation rate")
    if type(reference) not in (str, int, float):
        raise ValueError("missing displayed punctuation rate")
    expected = Decimal(str(reference))
    if not expected.is_finite() or expected < 0:
        raise ValueError("invalid displayed punctuation rate")
    # The retained v2 rates were generated as count * 1000.0 / words.
    # Require the exact float replay, not an arbitrary rounding tolerance.
    count = round(actual * native_words / 1000)
    if count * 1000.0 / native_words != actual:
        raise ValueError("rate does not reconstruct an integer event count")
    native = Fraction(count * 1000, native_words)
    adjusted = Fraction(count * 1000, displayed_words)
    ref = Fraction(expected)
    before, after = native - ref, adjusted - ref
    outcome = ("NARROWER" if abs(after) < abs(before) else
               "WIDER" if abs(after) > abs(before) else "UNCHANGED")
    return {
        "mark": mark, "scriptorium_events": count, "fantlab_displayed_rate": str(expected),
        "native_rate": _six(native), "fixed_event_rate": _six(adjusted),
        "native_signed_gap": _six(before), "fixed_event_signed_gap": _six(after),
        "denominator_effect": _six(adjusted - native), "absolute_gap_change": outcome,
    }


def _read_pinned(root: Path | None, path: str, blob: str) -> dict:
    if root is None:
        # Only the fixed receipt names declared above are requested by build_report.
        # Read the installed resource, never an ambient checkout or a network source.
        with files("scriptorium").joinpath("data", Path(path).name).open("rb") as stream:
            raw = stream.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("retained punctuation receipt exceeds size limit")
    else:
        from .analyze import _read_bounded_regular_file
        raw = _read_bounded_regular_file(root / path, 2_000_000, "retained punctuation receipt")
    if sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() != blob:
        raise ValueError("retained punctuation receipt blob drift")
    return json.loads(raw.decode("utf-8"))


def _pairs(key: str, data: dict) -> dict:
    if key == "anna":
        profiles = data["profiles"]
        body = data["source_text"]["normalized_sha256"]
        pairs = [(metric, row["actual"], row["expected"]) for metric, row in data["metrics"].items()]
    elif key == "samgin" or key in ADDITIONAL_REFERENCES:
        profiles = data["scriptorium"]["profiles"]
        body = data["body_identity"]["normalized_sha256"]
        pairs = [(row["metric_id"], row["actual"], row["fantlab_display"]) for row in data["metric_rows"]]
    else:
        profiles = data["scriptorium"]["profiles"]
        body = data["body_identity"]["raw_sha256"]
        pairs = [(row["metric_id"], row["scriptorium_raw_value"], row["fantlab_display_value"])
                 for row in data["metrics"]]
    if profiles["punctuation"] != "scriptorium-punctuation-v2" or profiles["normalization"] != "scriptorium-text-v1":
        raise ValueError("incompatible punctuation or normalization profile")
    needed = {"fantlab.general.words", *(PREFIX + mark + ".per_1000_words" for mark in MARKS)}
    selected = {}
    for metric, actual, expected in pairs:
        if metric in needed:
            if metric in selected:
                raise ValueError("duplicate retained metric")
            selected[metric] = (actual, expected)
    if set(selected) != needed:
        raise ValueError("incomplete retained punctuation coverage")
    native, displayed = map(_positive_words, selected["fantlab.general.words"])
    if key in ADDITIONAL_REFERENCES:
        _, _, _, url, date, words, rates = ADDITIONAL_REFERENCES[key]
        if (data["fantlab"]["analysis_url"] != url
                or data["fantlab"]["analysis_date"] != date or displayed != words):
            raise ValueError("additional reference identity mismatch")
        for mark, value in zip(MARKS, rates.split(), strict=True):
            metric = PREFIX + mark + ".per_1000_words"
            actual, old_reference = selected[metric]
            if old_reference is not None and Decimal(str(old_reference)) != Decimal(value):
                raise ValueError("additional reference conflicts with retained value")
            selected[metric] = (actual, value)
    rows = [_rate_row(mark, *selected[PREFIX + mark + ".per_1000_words"], native, displayed)
            for mark in MARKS]
    return {"body_sha256": body, "native_words": native, "fantlab_displayed_words": displayed,
            "rows": rows}


def _hyperboloid_work(data: dict) -> dict:
    pins = {
        "schema_version": "scriptorium-hyperboloid-retained-ci-v1",
        "candidate_id": "tolstoy-hyperboloid-garin-wikisource-ru",
        "ci_head": "1b6f3867e407806102d4acd8758c5b2df4c89229",
        "ci_run_id": 40469834658,
        "source_revision_id": 5014458,
        "source_body_characters": 499066,
        "source_body_sha256": HYPERBOLOID_BODY,
        "source_input_identity_with_fantlab": "unknown",
        "schema_profile": "scriptorium-deterministic-metrics-v4",
    }
    if (any(data.get(key) != value for key, value in pins.items())
            or data.get("source_text_committed") is not False
            or data.get("m2_parity_admissible") is not False):
        raise ValueError("Hyperboloid retained identity drift")
    needed = {"fantlab.general.words", *(PREFIX + mark + ".per_1000_words" for mark in MARKS)}
    selected = {}
    for row in data["metric_rows"]:
        metric = row["id"]
        if metric not in needed:
            continue
        if (metric in selected or row.get("status") != "measured"
                or row.get("kind") != "candidate"):
            raise ValueError("invalid or duplicate Hyperboloid metric")
        selected[metric] = row
    if set(selected) != needed:
        raise ValueError("incomplete Hyperboloid punctuation coverage")
    words = selected["fantlab.general.words"]
    native, displayed = map(_positive_words, (words["actual"], words["reference"]))
    if (native, displayed) != (71921, 69126):
        raise ValueError("Hyperboloid word denominator drift")
    rows = []
    for mark, reference in zip(MARKS, HYPERBOLOID_RATES.split(), strict=True):
        row = selected[PREFIX + mark + ".per_1000_words"]
        if row.get("reference") is not None and Decimal(str(row["reference"])) != Decimal(reference):
            raise ValueError("Hyperboloid reference conflicts with retained value")
        rows.append(_rate_row(mark, row["actual"], reference, native, displayed))
    return {
        "id": "hyperboloid", "title": "Гиперболоид инженера Гарина",
        "receipt_path": HYPERBOLOID_PATH, "receipt_git_blob": HYPERBOLOID_BLOB,
        "fantlab_url": HYPERBOLOID_URL, "fantlab_analysis_date": "2022-09-18",
        "reference_observed_date": "2026-12-30", "reference_observed_url": HYPERBOLOID_URL,
        "body_sha256": HYPERBOLOID_BODY, "native_words": native,
        "fantlab_displayed_words": displayed, "rows": rows,
        "source_revision_id": pins["source_revision_id"], "producing_ci_head": pins["ci_head"],
        "producing_ci_run_id": pins["ci_run_id"],
    }


def build_report(root: Path | None = None, *, extended: bool = False,
                 hyperboloid: bool = False) -> dict:
    if extended and hyperboloid:
        raise ValueError("select only one diagnostic scope")
    works = ([_hyperboloid_work(_read_pinned(root, HYPERBOLOID_PATH, HYPERBOLOID_BLOB))]
             if hyperboloid else [])
    for key, title, path, blob, url, date in (() if hyperboloid else WITNESSES):
        result = _pairs(key, _read_pinned(root, path, blob))
        works.append({"id": key, "title": title, "receipt_path": path, "receipt_git_blob": blob,
                      "fantlab_url": url, "fantlab_analysis_date": date, **result})
    if extended:
        for key, (title, path, blob, url, date, _, _) in ADDITIONAL_REFERENCES.items():
            result = _pairs(key, _read_pinned(root, path, blob))
            works.append({"id": key, "title": title, "receipt_path": path,
                          "receipt_git_blob": blob, "fantlab_url": url,
                          "fantlab_analysis_date": date,
                          "reference_observed_date": REFERENCE_OBSERVED_DATE,
                          "reference_observed_url": url + "?all=1",
                          **result})
    outcomes = [row["absolute_gap_change"] for work in works for row in work["rows"]]
    return {
        "schema_version": SCHEMA, "status": "DIAGNOSTIC_ONLY",
        "fantlab_input_identity": "UNKNOWN", "m2_source_matched_pass_count": 0,
        "rounding_evidence": "UNKNOWN", "corpus_admission": False,
        "punctuation_profile": "scriptorium-punctuation-v2",
        "unit": "occurrences/1000_words",
        "method": NOTE,
        "summary": {name: outcomes.count(name) for name in ("NARROWER", "WIDER", "UNCHANGED")},
        "works": works,
    }


def render_markdown(report: dict) -> str:
    lines = ["# Scriptorium · punctuation denominator sensitivity", "", NOTE, "",
             "All rates/gaps are per 1,000 words. Signed gap = rate minus displayed FantLab rate. "
             "Outcome compares unrounded rational absolute gaps; rates shown to six decimals.", ""]
    for work in report["works"]:
        lines += ["## " + work["title"], "",
                  f"Words: {work['native_words']} native; {work['fantlab_displayed_words']} displayed FantLab.",
                  f"Reference: {work['fantlab_url']} ({work['fantlab_analysis_date']}). "
                  f"Receipt Git blob: {work['receipt_git_blob']}.", "",
                  "| Mark | Events | FantLab | Native | Fixed events | Native gap | Fixed gap | Outcome |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
        if "reference_observed_date" in work:
            # Put separate observation provenance above the table, not in its rows.
            lines[-2:-2] = [
                f"Separate public reference observed {work['reference_observed_date']}: "
                f"{work['reference_observed_url']}.", "",
            ]
        fields = ("mark", "scriptorium_events", "fantlab_displayed_rate", "native_rate",
                  "fixed_event_rate", "native_signed_gap", "fixed_event_signed_gap", "absolute_gap_change")
        for row in work["rows"]:
            lines.append("| " + " | ".join(str(row[field]) for field in fields) + " |")
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    from .analyze import _write_new, LocalInputError
    from .csv_safety import write_utf8_stdout

    parser = argparse.ArgumentParser(description="Replay retained punctuation denominator sensitivity (not parity).")
    parser.add_argument("--root", type=Path,
                        help="Replay exact receipts from this checkout instead of the installed bundle")
    parser.add_argument("--format", choices=("json", "markdown", "html"), default="markdown")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--extended", action="store_true",
                       help="Include three additional pinned works and separately observed reference rates")
    scope.add_argument("--hyperboloid", action="store_true",
                       help="Replay the separately pinned Hyperboloid diagnostic (14 observations)")
    parser.add_argument("--output", type=Path, help="Create a new report; never overwrite")
    args = parser.parse_args(argv)
    try:
        report = build_report(args.root, extended=args.extended, hyperboloid=args.hyperboloid)
        if args.format == "html":
            from .punctuation_gap_html import render_html
            rendered = render_html(report)
        else:
            rendered = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                        if args.format == "json" else render_markdown(report))
        if args.output is None:
            write_utf8_stdout(rendered)
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists; choose another filename")
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, ArithmeticError, LocalInputError):
        parser.error("retained punctuation evidence invalid or destination unavailable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
