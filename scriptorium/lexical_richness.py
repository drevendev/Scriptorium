"""Private equal-token lexical richness, an independent extension."""
from __future__ import annotations

import argparse
import csv
import io
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

PROFILE = "scriptorium-lexical-rarefaction-v1"
DEFAULT_SIZES = (100, 1000, 10000)
MAX_SAMPLE_SIZE = 100000


def expected_distinct(frequencies, sample_size: int) -> float | None:
    """Expected observed types in a uniform sample of token positions without replacement."""
    if type(sample_size) is not int or not 1 <= sample_size <= MAX_SAMPLE_SIZE:
        raise ValueError("sample size must be an integer from 1 to 100000")
    spectrum, total = _frequency_spectrum(frequencies)
    return _expected_distinct_from_spectrum(spectrum, total, sample_size)


def _frequency_spectrum(frequencies):
    """Group positive type counts once for any number of sample sizes."""
    spectrum = Counter()
    total = 0
    for frequency in frequencies:
        if type(frequency) is not int or frequency <= 0:
            raise ValueError("type frequencies must be positive integers")
        spectrum[frequency] += 1
        total += frequency
    return spectrum, total


def _expected_distinct_from_spectrum(spectrum, total, sample_size):
    """Evaluate the existing formula on validated counts and sample size."""
    if sample_size > total:
        return None
    if sample_size == total:
        return float(sum(spectrum.values()))
    if sample_size == 1:
        return 1.0

    def presence(frequency):
        if frequency + sample_size > total:
            return 1.0
        # C(N-f,m)/C(N,m) = C(N-m,f)/C(N,f). Use the shorter product.
        steps, excluded = sorted((frequency, sample_size))
        log_absence = math.fsum(
            math.log1p(-excluded / (total - i)) for i in range(steps)
        )
        return -math.expm1(log_absence)

    return round(math.fsum(spectrum[f] * presence(f) for f in sorted(spectrum)), 6)


def build_report(left: str, right: str, sizes=DEFAULT_SIZES) -> dict:
    from .analyze import MAX_ANALYSIS_BYTES, REPRESENTATIVE_CHARACTERS
    from .text import NORMALIZATION_PROFILE, normalize_text
    from .vocabulary import VOCABULARY_PROFILE, _iter_vocabulary_lexemes

    sizes = tuple(sizes)
    if not sizes or any(type(m) is not int or not 1 <= m <= MAX_SAMPLE_SIZE for m in sizes):
        raise ValueError("sample sizes must be integers from 1 to 100000")
    if len(sizes) > 10 or len(set(sizes)) != len(sizes):
        raise ValueError("provide at most ten distinct sample sizes")

    def witness(text):
        if type(text) is not str or len(text.encode("utf-8")) > MAX_ANALYSIS_BYTES:
            raise ValueError("input must be bounded UTF-8 text")
        normalized = normalize_text(text)
        counts = Counter(_iter_vocabulary_lexemes(normalized))
        spectrum, total = _frequency_spectrum(counts.values())
        return ({"normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
                 "characters_including_spaces": len(normalized),
                 "word_tokens": total, "distinct_forms": len(counts),
                 "meets_300000_character_floor": len(normalized) >= REPRESENTATIVE_CHARACTERS},
                (spectrum, total))

    a, af = witness(left)
    b, bf = witness(right)
    rows = []
    for size in sorted(sizes):
        x = _expected_distinct_from_spectrum(*af, size)
        y = _expected_distinct_from_spectrum(*bf, size)
        rows.append({"sample_word_tokens": size, "left_expected_distinct_forms": x,
                     "right_expected_distinct_forms": y,
                     "right_minus_left_expected_forms": None if x is None or y is None else round(y-x, 6),
                     "status": "COMPARABLE" if x is not None and y is not None else "INSUFFICIENT_TOKENS"})
    return {"profile": PROFILE, "compatibility_status": "extension",
            "normalization_profile": NORMALIZATION_PROFILE, "vocabulary_profile": VOCABULARY_PROFILE,
            "dictionary_dependency": None, "sampling": "uniform token positions without replacement; no order model",
            "left": a, "right": b, "rows": rows, "corpus_admission": "NOT_VERIFIED",
            "public_release_ready": False, "metadata_verified": False,
            "scientific_boundary": "Private descriptive extension; not author attribution, rights verification, statistical confidence or FantLab parity. Short texts are nonrepresentative."}


def render_markdown(report: dict) -> str:
    def display(value):
        return "NOT_RUN" if value is None else f"{value:.6f}"
    lines = ["# Equal-token lexical richness", "", report["scientific_boundary"], "",
             "Expected distinct surface forms at the same sample size (not a contiguous passage).",
             "", f"Left: {report['left']['word_tokens']} tokens; right: {report['right']['word_tokens']} tokens.",
             "", "| Sample tokens | Left forms | Right forms | Right minus left | Status |",
             "| ---: | ---: | ---: | ---: | --- |"]
    for row in report["rows"]:
        lines.append(f"| {row['sample_word_tokens']} | {display(row['left_expected_distinct_forms'])} | "
                     f"{display(row['right_expected_distinct_forms'])} | "
                     f"{display(row['right_minus_left_expected_forms'])} | {row['status']} |")
    return "\n".join(lines) + "\n"


def render_csv(report: dict) -> str:
    """Export freshly computed aggregate rows; missing numeric values stay empty."""
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    witness_fields = ("normalized_sha256", "characters_including_spaces", "word_tokens",
                      "distinct_forms", "meets_300000_character_floor")
    metadata_fields = ("profile", "compatibility_status", "normalization_profile",
                       "vocabulary_profile", "sampling", "corpus_admission",
                       "public_release_ready", "metadata_verified", "scientific_boundary")
    metrics = ("left_expected_distinct_forms", "right_expected_distinct_forms",
               "right_minus_left_expected_forms")
    writer.writerow(["sample_word_tokens", *metrics, "status", *metadata_fields,
                     *(f"{side}_{field}" for side in ("left", "right") for field in witness_fields)])
    for row in report["rows"]:
        writer.writerow([row["sample_word_tokens"],
                         *("" if row[key] is None else f"{row[key]:.6f}" for key in metrics),
                         row["status"], *(report[key] for key in metadata_fields),
                         *(report[side][field] for side in ("left", "right") for field in witness_fields)])
    return output.getvalue()


def main(argv=None) -> int:
    from .analyze import LocalInputError, _read_bounded_regular_file, _write_new
    from .lexical_contrast import _read_local_lexical_text

    parser = argparse.ArgumentParser(description="Compare lexical richness at equal token counts in local TXT or EPUB, privately.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--left-kind", choices=("text", "epub"), help="Explicit left source type; requires --right-kind")
    parser.add_argument("--right-kind", choices=("text", "epub"), help="Explicit right source type; requires --left-kind")
    parser.add_argument("--sample-size", type=int, action="append")
    parser.add_argument("--format", choices=("json", "markdown", "csv", "html"), default="markdown")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="new local destination; never overwrite")
    mode.add_argument("--check", type=Path, help="verify exact saved report bytes; Markdown checks aggregates only")
    args = parser.parse_args(argv)
    if (args.left_kind is None) != (args.right_kind is None):
        parser.error("both --left-kind and --right-kind are required")
    try:
        texts = [_read_local_lexical_text(path, kind or "text")
                 for path, kind in ((args.left, args.left_kind), (args.right, args.right_kind))]
        report = build_report(*texts, sizes=args.sample_size or DEFAULT_SIZES)
        if args.format == "json":
            output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        elif args.format == "csv":
            output = render_csv(report)
        elif args.format == "html":
            from .lexical_richness_html import render_html

            output = render_html(report)
        else:
            output = render_markdown(report)
        if args.check is not None:
            expected = output.encode("utf-8")
            if _read_bounded_regular_file(args.check, len(expected), "saved comparison") != expected:
                parser.error("report differs from the exact lexical-richness replay")
        elif args.output is None:
            if args.format == "csv":
                from .csv_safety import write_csv_stdout

                write_csv_stdout(output)
            else:
                print(output, end="")
        else:
            _write_new(args.output, output)
    except FileExistsError:
        parser.error("output already exists; choose a different destination")
    except (OSError, UnicodeError, LocalInputError, ValueError, TypeError):
        parser.error("unable to compare inputs: check UTF-8 regular files or EPUB sources, sample sizes and output destination")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
