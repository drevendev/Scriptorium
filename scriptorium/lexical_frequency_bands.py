"""Private aggregate surface-form frequency bands; not FantLab metrics."""
from __future__ import annotations

from collections import Counter
from hashlib import sha256

PROFILE = "scriptorium-lexical-frequency-bands-v1"
BANDS = ("1", "2", "3-5", "6-10", "11+")


def summarize_frequencies(frequencies):
    """Partition positive integer type frequencies into fixed occurrence bands."""
    types = dict.fromkeys(BANDS, 0)
    tokens = dict.fromkeys(BANDS, 0)
    for count in frequencies:
        if type(count) is not int or count <= 0:
            raise ValueError("type frequencies must be positive integers")
        band = ("1" if count == 1 else "2" if count == 2 else
                "3-5" if count <= 5 else "6-10" if count <= 10 else "11+")
        types[band] += 1
        tokens[band] += count
    total_types, total_tokens = sum(types.values()), sum(tokens.values())
    return {
        "status": "OBSERVED" if total_tokens else "NOT_RUN_EMPTY",
        "distinct_forms": total_types,
        "word_tokens": total_tokens,
        "bands": [{"occurrences_per_form": band,
                   "distinct_forms": types[band], "word_tokens": tokens[band],
                   "type_share_percent": round(100 * types[band] / total_types, 6) if total_types else None,
                   "token_share_percent": round(100 * tokens[band] / total_tokens, 6) if total_tokens else None}
                  for band in BANDS],
    }


def build_report(left: str, right: str) -> dict:
    from .analyze import MAX_ANALYSIS_BYTES, REPRESENTATIVE_CHARACTERS
    from .text import NORMALIZATION_PROFILE, normalize_text
    from .vocabulary import VOCABULARY_PROFILE, _iter_vocabulary_lexemes_normalized

    def witness(text):
        if type(text) is not str or len(text.encode("utf-8")) > MAX_ANALYSIS_BYTES:
            raise ValueError("input must be bounded UTF-8 text")
        normalized = normalize_text(text)
        counts = Counter(_iter_vocabulary_lexemes_normalized(normalized))
        return {"normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
                "characters_including_spaces": len(normalized),
                "meets_300000_character_floor": len(normalized) >= REPRESENTATIVE_CHARACTERS,
                **summarize_frequencies(counts.values())}

    return {"profile": PROFILE, "compatibility_status": "extension",
            "normalization_profile": NORMALIZATION_PROFILE, "vocabulary_profile": VOCABULARY_PROFILE,
            "dictionary_dependency": None, "left": witness(left), "right": witness(right),
            "corpus_admission": "NOT_VERIFIED", "public_release_ready": False,
            "scientific_boundary": "Private descriptive surface-form counts; sensitive to text length. Short texts are nonrepresentative. Not author attribution, rights verification or FantLab parity."}


def render_markdown(report: dict) -> str:
    def share(value):
        return "NOT_RUN" if value is None else f"{value:.6f}%"

    a, b = report["left"], report["right"]
    lines = ["# Scriptorium · lexical frequency bands", "", report["scientific_boundary"], "",
             f"Left: {a['word_tokens']} tokens / {a['distinct_forms']} forms ({a['status']}).",
             f"Right: {b['word_tokens']} tokens / {b['distinct_forms']} forms ({b['status']}).", "",
             "Type shares use all distinct forms; token shares use all word tokens in that input.", "",
             "| Occurrences per form | Left forms | Left type share | Left token share | Right forms | Right type share | Right token share |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for x, y in zip(a["bands"], b["bands"], strict=True):
        lines.append(f"| {x['occurrences_per_form']} | {x['distinct_forms']} | {share(x['type_share_percent'])} | {share(x['token_share_percent'])} | {y['distinct_forms']} | {share(y['type_share_percent'])} | {share(y['token_share_percent'])} |")
    lines += ["", "## Input evidence", ""]
    for label, w in (("Left", a), ("Right", b)):
        note = "length floor met; admission unverified" if w["meets_300000_character_floor"] else "short-text limitation"
        lines.append(f"- {label}: {w['characters_including_spaces']} characters including spaces; {note}; normalized SHA-256 `{w['normalized_sha256']}`.")
    lines += ["", f"Profiles: `{report['profile']}`, `{report['normalization_profile']}`, `{report['vocabulary_profile']}`.",
              "Corpus admission NOT_VERIFIED; public release not cleared. No source forms or form-level hashes."]
    return "\n".join(lines) + "\n"


def _render_csv(report: dict) -> str:
    """Serialize a freshly built private report as ten source-free band rows."""
    import csv
    from io import StringIO

    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("side", "status", "occurrences_per_form", "distinct_forms",
                     "word_tokens", "type_share_percent", "token_share_percent",
                     "total_distinct_forms", "total_word_tokens",
                     "characters_including_spaces", "meets_300000_character_floor",
                     "normalized_sha256", "profile", "normalization_profile",
                     "vocabulary_profile", "compatibility_status", "corpus_admission",
                     "public_release_ready", "scientific_boundary"))

    def share(value):
        return "" if value is None else f"{value:.6f}"

    for side in ("left", "right"):
        witness = report[side]
        for band in witness["bands"]:
            writer.writerow((side, witness["status"], band["occurrences_per_form"],
                             band["distinct_forms"], band["word_tokens"],
                             share(band["type_share_percent"]), share(band["token_share_percent"]),
                             witness["distinct_forms"], witness["word_tokens"],
                             witness["characters_including_spaces"],
                             str(witness["meets_300000_character_floor"]).lower(),
                             witness["normalized_sha256"], report["profile"],
                             report["normalization_profile"], report["vocabulary_profile"],
                             report["compatibility_status"], report["corpus_admission"],
                             str(report["public_release_ready"]).lower(),
                             report["scientific_boundary"]))
    return output.getvalue()


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    from .analyze import _read_bounded_regular_file, _write_new
    from .csv_safety import write_utf8_stdout
    from .lexical_contrast import _read_local_lexical_text

    parser = argparse.ArgumentParser(description="Compare private TXT/EPUB surface-form frequency bands.")
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--left-kind", choices=("text", "epub"))
    parser.add_argument("--right-kind", choices=("text", "epub"))
    parser.add_argument("--format", choices=("json", "markdown", "csv", "html"), default="markdown")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="create a new private report")
    mode.add_argument("--check", type=Path, help="verify exact replay without modifying the report")
    args = parser.parse_args(argv)
    if (args.left_kind is None) != (args.right_kind is None):
        parser.error("both --left-kind and --right-kind are required")
    try:
        texts = [_read_local_lexical_text(path, kind or "text") for path, kind in
                 ((args.left, args.left_kind), (args.right, args.right_kind))]
        report = build_report(*texts)
        if args.format == "json":
            rendered = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        elif args.format == "csv":
            rendered = _render_csv(report)
        elif args.format == "html":
            from .lexical_frequency_html import render_html

            rendered = render_html(report)
        else:
            rendered = render_markdown(report)
        if args.check is not None:
            expected = rendered.encode("utf-8")
            if _read_bounded_regular_file(args.check, len(expected), "saved comparison") != expected:
                parser.error("report differs from the exact lexical frequency replay")
        elif args.output is None:
            write_utf8_stdout(rendered)
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists; choose a different destination")
    except (OSError, UnicodeError, ValueError, TypeError):
        parser.error("unable to compare inputs: check local UTF-8/EPUB sources and output destination")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
