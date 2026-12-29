"""Descriptive contiguous-window surface-form richness (not FantLab UASZ)."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256

from .text import NORMALIZATION_PROFILE, normalize_text
from .vocabulary import VOCABULARY_PROFILE, _iter_vocabulary_lexemes_normalized, _iter_rolling_unique_counts

PROFILE = "scriptorium-contiguous-lexical-windows-v1"
DEFAULT_WINDOW = 1000
DISPERSION_PROFILE = "scriptorium-window-population-dispersion-v1"
DISPERSION_FIELDS = (
    ("sum_squared_distinct_forms", "Sum of squared distinct-form counts"),
    ("population_sd_distinct_forms", "Population SD (forms per window)"),
)
DISPERSION_NOTE = "Population SD over all complete overlapping windows, not a standard error or confidence interval. Missing windows have null SD; a single window has zero SD."
RANDOM_BASELINE_PROFILE = "scriptorium-window-random-baseline-v1"
RANDOM_BASELINE_FIELDS = (
    ("expected_distinct_forms", "Expected forms (random positions)"),
    ("mean_minus_expected_forms", "Window mean minus expectation (forms)"),
    ("mean_minus_expected_percent", "Window mean minus expectation (%)"),
)
RANDOM_BASELINE_NOTE = (
    "Random token positions without replacement, at the same sample size as the complete windows. "
    "Difference = window mean minus expectation; percent = 100 × difference / expectation. "
    "Both use the reported six-decimal observations; percentage rounded to six places. "
    "This is a descriptive comparison, not a significance test or an author score."
)


def _dispersion(count: int, total: int, sum_squares: int) -> dict:
    """Population dispersion from exact integer moments, without a window series."""
    from decimal import Decimal, ROUND_HALF_EVEN, localcontext

    deviation = None
    if count:
        numerator = count * sum_squares - total * total
        with localcontext() as context:
            context.prec = 40
            context.rounding = ROUND_HALF_EVEN
            deviation = float(round(Decimal(numerator).sqrt() / count, 6))
    return {"sum_squared_distinct_forms": sum_squares,
            "population_sd_distinct_forms": deviation}


def summarize(lexemes, window_size: int = DEFAULT_WINDOW, *, include_dispersion: bool = False) -> dict:
    """Summarize every complete step-one window; never emit individual counts or forms."""
    if type(window_size) is not int or not 1 <= window_size <= 100000:
        raise ValueError("window size must be an integer from 1 to 100000")
    if type(include_dispersion) is not bool:
        raise ValueError("include_dispersion must be boolean")
    count = total = sum_squares = 0
    minimum = maximum = None
    for distinct in _iter_rolling_unique_counts(lexemes, window_size):
        count += 1
        total += distinct
        if include_dispersion:
            sum_squares += distinct * distinct
        if minimum is None or distinct < minimum:
            minimum = distinct
        if maximum is None or distinct > maximum:
            maximum = distinct
    summary = {
        "window_count": count,
        "sum_distinct_forms": total,
        "min_distinct_forms": minimum,
        "max_distinct_forms": maximum,
        "mean_distinct_forms": round(total / count, 6) if count else None,
        "status": "OBSERVED" if count else "INSUFFICIENT_TOKENS",
    }
    if include_dispersion:
        summary["dispersion"] = _dispersion(count, total, sum_squares)
    return summary


def _random_baseline(lexemes, window_size: int, observed_mean: float | None) -> dict:
    """Compare a complete-window mean to the same-size random-position expectation."""
    from decimal import Decimal, ROUND_HALF_EVEN, localcontext
    from .lexical_richness import expected_distinct

    frequencies = lexemes if isinstance(lexemes, Counter) else Counter(lexemes)
    expected = expected_distinct(frequencies.values(), window_size)
    if expected is None and observed_mean is None:
        return {"status": "INSUFFICIENT_TOKENS", "expected_distinct_forms": None,
                "mean_minus_expected_forms": None, "mean_minus_expected_percent": None}
    if expected is None or observed_mean is None or expected <= 0:
        raise ValueError("random expectation and complete-window coverage disagree")
    # Use the already reported six-place observations, not hidden precision.
    with localcontext() as context:
        context.prec = 40
        context.rounding = ROUND_HALF_EVEN
        reference = Decimal(str(expected))
        difference = Decimal(str(observed_mean)) - reference
        percent = round(100 * difference / reference, 6)
    return {"status": "OBSERVED", "expected_distinct_forms": expected,
            "mean_minus_expected_forms": float(difference) or 0.0,
            "mean_minus_expected_percent": float(percent) or 0.0}


def build_report(left: str, right: str, window_size: int = DEFAULT_WINDOW, *,
                 include_random_baseline: bool = False, include_dispersion: bool = False) -> dict:
    from .analyze import MAX_ANALYSIS_BYTES, REPRESENTATIVE_CHARACTERS

    if type(include_random_baseline) is not bool:
        raise ValueError("include_random_baseline must be boolean")

    def witness(text):
        if type(text) is not str or len(text.encode("utf-8")) > MAX_ANALYSIS_BYTES:
            raise ValueError("input must be bounded UTF-8 text")
        normalized = normalize_text(text)
        frequencies: Counter[str] = Counter()

        def tracked_lexemes():
            for lexeme in _iter_vocabulary_lexemes_normalized(normalized):
                frequencies[lexeme] += 1
                yield lexeme

        summary = summarize(tracked_lexemes(), window_size, include_dispersion=include_dispersion)
        witness = {
            "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
            "characters_including_spaces": len(normalized),
            "word_tokens": frequencies.total(),
            "distinct_forms": len(frequencies),
            "meets_300000_character_floor": len(normalized) >= REPRESENTATIVE_CHARACTERS,
            "summary": summary,
        }
        baseline = (_random_baseline(frequencies, window_size, summary["mean_distinct_forms"])
                    if include_random_baseline else None)
        return witness, baseline

    (a, a_baseline), (b, b_baseline) = witness(left), witness(right)
    x, y = (w["summary"]["mean_distinct_forms"] for w in (a, b))
    report = {
        "profile": PROFILE,
        "compatibility_status": "extension",
        "normalization_profile": NORMALIZATION_PROFILE,
        "vocabulary_profile": VOCABULARY_PROFILE,
        "dictionary_dependency": None,
        "window_word_tokens": window_size,
        "window_step_tokens": 1,
        "window_policy": "complete contiguous windows only; all normalized surface forms",
        "left": a,
        "right": b,
        "right_minus_left_mean_forms": None if x is None or y is None else round(y - x, 6),
        "corpus_admission": "NOT_VERIFIED",
        "public_release_ready": False,
        "scientific_boundary": "Overlapping windows are dependent descriptive observations, not confidence estimates, author attribution, or FantLab dictionary-filtered UASZ. Short texts are nonrepresentative.",
    }
    if include_dispersion:
        report["dispersion_profile"] = DISPERSION_PROFILE
    if include_random_baseline:
        from .lexical_richness import PROFILE as expectation_profile
        report["random_baseline"] = {
            "profile": RANDOM_BASELINE_PROFILE,
            "expectation_profile": expectation_profile,
            "sample_word_tokens": window_size,
            "method": RANDOM_BASELINE_NOTE,
            "left": a_baseline,
            "right": b_baseline,
        }
    return report


def render_markdown(report: dict) -> str:
    """Present aggregate-only results of a freshly built private report."""
    def value(number):
        return "—" if number is None else str(number)

    lines = ["# Scriptorium · contiguous lexical richness", "",
             report["scientific_boundary"], "",
             f"Window: {report['window_word_tokens']} word tokens; step: 1 token.",
             "Complete windows only; distinct normalized surface forms, no dictionary.",
             "", "| Observation | Left | Right |",
             "| --- | ---: | ---: |"]
    a, b = report["left"], report["right"]
    for field, label in (("characters_including_spaces", "Characters including spaces"),
                         ("word_tokens", "Word tokens"),
                         ("distinct_forms", "Distinct forms in entire input")):
        lines.append(f"| {label} | {a[field]} | {b[field]} |")
    for field, label in (("window_count", "Complete windows"),
                         ("sum_distinct_forms", "Sum of distinct-form counts"),
                         ("min_distinct_forms", "Minimum forms per window"),
                         ("max_distinct_forms", "Maximum forms per window"),
                         ("mean_distinct_forms", "Mean forms per window"),
                         ("status", "Status")):
        lines.append(f"| {label} | {value(a['summary'][field])} | {value(b['summary'][field])} |")
    if "dispersion_profile" in report:
        for field, label in DISPERSION_FIELDS:
            lines.append(f"| {label} | {value(a['summary']['dispersion'][field])} | {value(b['summary']['dispersion'][field])} |")
    baseline = report.get("random_baseline")
    if baseline is not None:
        for field, label in RANDOM_BASELINE_FIELDS:
            lines.append(f"| {label} | {value(baseline['left'][field])} | {value(baseline['right'][field])} |")
        lines += ["", RANDOM_BASELINE_NOTE, "",
                  f"Baseline profiles: `{baseline['profile']}`, `{baseline['expectation_profile']}`."]
    if "dispersion_profile" in report:
        lines += ["", DISPERSION_NOTE, "", f"Dispersion profile: `{report['dispersion_profile']}`."]
    lines += ["", f"Right minus left mean forms: {value(report['right_minus_left_mean_forms'])}.",
              "A missing mean is not zero. INSUFFICIENT_TOKENS means no complete window.",
              "", "## Input evidence", ""]
    for label, witness in (("Left", a), ("Right", b)):
        size_note = ("length floor met; admission unverified" if witness["meets_300000_character_floor"]
                     else "below 300,000 characters; short-text limitation")
        lines.append(f"- {label}: normalized SHA-256 `{witness['normalized_sha256']}`; {size_note}.")
    lines += ["", f"Profiles: `{report['profile']}`, `{report['normalization_profile']}`, "
              f"`{report['vocabulary_profile']}`.", "",
              "Private extension; corpus admission NOT_VERIFIED; public release not cleared. "
              "No source words or individual window observations are included."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json
    from pathlib import Path
    from .analyze import _read_bounded_regular_file, _write_new
    from .lexical_contrast import _read_local_lexical_text

    parser = argparse.ArgumentParser(description="Compare complete contiguous word-token windows in local TXT or EPUB privately.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--left-kind", choices=("text", "epub"), help="Explicit left source type; requires --right-kind")
    parser.add_argument("--right-kind", choices=("text", "epub"), help="Explicit right source type; requires --left-kind")
    parser.add_argument("--window-size", type=int, default=DEFAULT_WINDOW,
                        help="word tokens per complete window (1–100000; default 1000)")
    parser.add_argument("--random-baseline", action="store_true",
                        help="also compare each mean with a same-size random-position expectation")
    parser.add_argument("--dispersion", action="store_true",
                        help="include population standard deviation of complete-window counts")
    parser.add_argument("--format", choices=("json", "markdown", "html", "csv"), default="markdown")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="new local destination; never overwrite")
    mode.add_argument("--check", type=Path, help="verify a saved comparison byte-for-byte; never modify")
    args = parser.parse_args(argv)
    if (args.left_kind is None) != (args.right_kind is None):
        parser.error("both --left-kind and --right-kind are required")
    if not 1 <= args.window_size <= 100000:
        parser.error("window size must be an integer from 1 to 100000")
    try:
        texts = [_read_local_lexical_text(path, kind or "text")
                 for path, kind in ((args.left, args.left_kind), (args.right, args.right_kind))]
        report = build_report(*texts, window_size=args.window_size,
                              include_random_baseline=args.random_baseline, include_dispersion=args.dispersion)
        if args.format == "html":
            from .lexical_windows_html import render_html
            rendered = render_html(report)
        elif args.format == "csv":
            from .lexical_windows_csv import render_csv
            rendered = render_csv(report)
        else:
            rendered = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                        if args.format == "json" else render_markdown(report))
        if args.check is not None:
            expected = rendered.encode("utf-8")
            if _read_bounded_regular_file(args.check, len(expected), "saved comparison") != expected:
                parser.error("report differs from the exact lexical-windows replay")
        elif args.output is None:
            from .csv_safety import write_utf8_stdout

            write_utf8_stdout(rendered)
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists; choose a different destination")
    except (OSError, UnicodeError, ValueError, TypeError):
        parser.error("unable to compare inputs: check UTF-8 regular files or EPUB sources, size and output destination")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
