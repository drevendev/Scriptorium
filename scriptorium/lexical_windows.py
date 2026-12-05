"""Descriptive contiguous-window surface-form richness (not FantLab UASZ)."""
from __future__ import annotations

from hashlib import sha256

from .text import NORMALIZATION_PROFILE, normalize_text
from .vocabulary import VOCABULARY_PROFILE, vocabulary_lexemes, _iter_rolling_unique_counts

PROFILE = "scriptorium-contiguous-lexical-windows-v1"
DEFAULT_WINDOW = 1000


def summarize(lexemes, window_size: int = DEFAULT_WINDOW) -> dict:
    """Summarize every complete step-one window; never emit individual counts or forms."""
    if type(window_size) is not int or not 1 <= window_size <= 100000:
        raise ValueError("window size must be an integer from 1 to 100000")
    count = total = 0
    minimum = maximum = None
    for distinct in _iter_rolling_unique_counts(lexemes, window_size):
        count += 1
        total += distinct
        if minimum is None or distinct < minimum:
            minimum = distinct
        if maximum is None or distinct > maximum:
            maximum = distinct
    return {
        "window_count": count,
        "sum_distinct_forms": total,
        "min_distinct_forms": minimum,
        "max_distinct_forms": maximum,
        "mean_distinct_forms": round(total / count, 6) if count else None,
        "status": "OBSERVED" if count else "INSUFFICIENT_TOKENS",
    }


def build_report(left: str, right: str, window_size: int = DEFAULT_WINDOW) -> dict:
    from .analyze import MAX_ANALYSIS_BYTES, REPRESENTATIVE_CHARACTERS

    def witness(text):
        if type(text) is not str or len(text.encode("utf-8")) > MAX_ANALYSIS_BYTES:
            raise ValueError("input must be bounded UTF-8 text")
        normalized = normalize_text(text)
        lexemes = vocabulary_lexemes(normalized)
        return {
            "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
            "characters_including_spaces": len(normalized),
            "word_tokens": len(lexemes),
            "distinct_forms": len(set(lexemes)),
            "meets_300000_character_floor": len(normalized) >= REPRESENTATIVE_CHARACTERS,
            "summary": summarize(lexemes, window_size),
        }

    a, b = witness(left), witness(right)
    x, y = (w["summary"]["mean_distinct_forms"] for w in (a, b))
    return {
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
    from .analyze import MAX_ANALYSIS_BYTES, _read_bounded_regular_file, _write_new

    parser = argparse.ArgumentParser(description="Compare complete contiguous word-token windows privately.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--window-size", type=int, default=DEFAULT_WINDOW,
                        help="word tokens per complete window (1–100000; default 1000)")
    parser.add_argument("--format", choices=("json", "markdown", "html"), default="markdown")
    parser.add_argument("--output", type=Path, help="new local destination; never overwrite")
    args = parser.parse_args(argv)
    if not 1 <= args.window_size <= 100000:
        parser.error("window size must be an integer from 1 to 100000")
    try:
        texts = [_read_bounded_regular_file(path, MAX_ANALYSIS_BYTES, "manuscript").decode("utf-8")
                 for path in (args.left, args.right)]
        report = build_report(*texts, window_size=args.window_size)
        if args.format == "html":
            from .lexical_windows_html import render_html
            rendered = render_html(report)
        else:
            rendered = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                        if args.format == "json" else render_markdown(report))
        if args.output is None:
            print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists; choose a different destination")
    except (OSError, UnicodeError, ValueError, TypeError):
        parser.error("unable to compare inputs: check UTF-8 regular files, size and output destination")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
