"""Private opt-in reports for the inferred UASZ-3000 window series."""
from __future__ import annotations

import argparse
from array import array
from collections.abc import Callable, Iterable, Iterator
from hashlib import sha256
from html import escape
from itertools import islice
import io
import json
import os
from pathlib import Path
import stat
import tempfile
from typing import BinaryIO, TextIO

from .analyze import (
    MAX_ANALYSIS_BYTES, MAX_DICTIONARY_BYTES, REPRESENTATIVE_CHARACTERS,
    LocalInputError, _read_bounded_regular_file, _read_bounded_stdin, _write_new, _write_new_with,
)
from .epub import EpubError, MAX_ARCHIVE_BYTES, extract_epub
from .text import NORMALIZATION_PROFILE, normalize_text
from .vocabulary import _analyze_uasz_dynamics

SCHEMA = "scriptorium-uasz-report-v1"
MAX_CHART_BINS = 120
BOUNDARY = ("Inferred candidate, not FantLab parity. The original dictionary and plotting "
            "policy are unknown. Overlapping windows are dependent descriptive observations, "
            "not independent samples or author identification.")


def build_report(raw: bytes, dictionary_words, dictionary_profile: str) -> dict:
    return _build_report(raw, dictionary_words, dictionary_profile, collect_counts=None)


def _build_report(
    raw: bytes, dictionary_words, dictionary_profile: str, *,
    collect_counts: Callable[[Iterator[int]], tuple[Iterable[int], int, int]] | None,
) -> dict:
    text = raw.decode("utf-8")
    normalized = normalize_text(text)
    dynamics = _analyze_uasz_dynamics(
        text, dictionary_words=dictionary_words, dictionary_profile=dictionary_profile,
        collect_counts=collect_counts,
    )
    return {"schema_version": SCHEMA, "scientific_boundary": BOUNDARY,
            "source": {"raw_sha256": sha256(raw).hexdigest(), "byte_count": len(raw),
                       "normalized_sha256": sha256(normalized.encode("utf-8")).hexdigest(),
                       "normalized_character_count": len(normalized),
                       "normalization_profile": NORMALIZATION_PROFILE,
                       "source_text_embedded": False},
            "representativeness": {"calibration_threshold_characters": REPRESENTATIVE_CHARACTERS,
                                   "meets_length_threshold": len(normalized) >= REPRESENTATIVE_CHARACTERS,
                                   "note": "Length alone does not establish corpus eligibility."},
            "dynamics": dynamics}


def _spool_window_counts(series: Iterator[int], spool: BinaryIO) -> tuple[Iterator[int], int, int]:
    """Store only derived counts in a private temporary file, in bounded batches."""
    batch_size = 4096
    window_count = total = 0
    while batch := array("H", islice(series, batch_size)):
        data = batch.tobytes()
        if spool.write(data) != len(data):
            raise OSError("short window-count spool write")
        window_count += len(batch)
        total += sum(batch)
    spool.seek(0)

    def replay() -> Iterator[int]:
        remaining = window_count
        while remaining:
            block = array("H")
            count = min(batch_size, remaining)
            data = spool.read(count * block.itemsize)
            if len(data) != count * block.itemsize:
                raise OSError("short window-count spool read")
            block.frombytes(data)
            yield from block
            remaining -= count
        if spool.read(1):
            raise OSError("unexpected window-count spool data")

    return replay(), window_count, total


def chart_bins(counts: list[int]) -> list[tuple[int, int, int, int, float]]:
    """Partition every window exactly once; each row is [start, end), min/max/mean."""
    n = len(counts)
    size = min(n, MAX_CHART_BINS)
    rows = []
    for i in range(size):
        start, end = i * n // size, (i + 1) * n // size
        group = counts[start:end]
        rows.append((start, end, min(group), max(group), sum(group) / len(group)))
    return rows


def render_html(report: dict) -> str:
    d, source = report["dynamics"], report["source"]
    dep = d["dictionary_dependency"]
    n = d["window_count"]
    bins = chart_bins(d["counts"])
    if bins:
        ceiling = max(1, max(row[3] for row in bins))
        def x(start, end):
            return 375 if n == 1 else 65 + 620 * (start + end - 1) / (2 * (n - 1))
        def y(value):
            return 195 - 155 * value / ceiling
        marks = "".join(
            f'<line x1="{x(a,b):.3f}" x2="{x(a,b):.3f}" y1="{y(lo):.3f}" y2="{y(hi):.3f}" stroke="#315e8b" stroke-width="2"/>'
            f'<circle cx="{x(a,b):.3f}" cy="{y(avg):.3f}" r="2.5" fill="#8b3d20"/>'
            for a, b, lo, hi, avg in bins)
        graph = ('<div class="chart-wrap" tabindex="0" role="region" aria-label="Scrollable UASZ chart">'
                 f'<svg viewBox="0 0 720 240" role="img" aria-labelledby="chart-title chart-desc">'
                 '<title id="chart-title">UASZ-3000 by window start</title>'
                 '<desc id="chart-desc">Blue vertical ranges show minimum and maximum; brown dots show means. Bin counts and rounded means are in the table.</desc>'
                 '<path d="M65 40V195H685" fill="none" stroke="currentColor"/>'
                 f'<text x="58" y="44" text-anchor="end">{ceiling}</text><text x="58" y="199" text-anchor="end">0</text>'
                 f'{marks}<text x="{375 if n == 1 else 65}" y="217" text-anchor="{"middle" if n == 1 else "start"}">0</text>'
                 + (f'<text x="685" y="217" text-anchor="end">{n-1}</text>' if n > 1 else '') +
                 '<text x="375" y="237" text-anchor="middle">Window start (zero-based word index)</text></svg></div>')
        rows = "".join(f"<tr><td>{a}</td><td>{b-1}</td><td>{b-a}</td><td>{lo}</td><td>{hi}</td><td>{avg:.6f}</td></tr>"
                       for a,b,lo,hi,avg in bins)
        graph += (f'<p>{len(bins)} contiguous display bins; blue range = min/max, brown dot = mean. '
                  'Means are displayed to six decimals. The chart is a summary; JSON retains every exact window count.</p>'
                  '<div class="table-wrap" tabindex="0" role="region" aria-label="Window bin table"><table>'
                  '<caption>Unique dictionary forms per window; inclusive start-index ranges</caption>'
                  '<thead><tr><th scope="col">First start</th><th scope="col">Last start</th>'
                  '<th scope="col">Windows</th><th scope="col">Min</th><th scope="col">Max</th>'
                  '<th scope="col">Mean</th></tr></thead><tbody>' + rows + '</tbody></table></div>')
    else:
        graph = '<p>No complete 3,000-word window. Mean is unavailable, not zero.</p>'
    mean = "Unavailable" if d["mean"] is None else f'{d["mean"]:.6f}'
    length_note = ("Length floor met; corpus eligibility remains separate." if report["representativeness"]["meets_length_threshold"]
                   else "Short input: valid local analysis, not representative for corpus/profile admission.")
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scriptorium · UASZ-3000 dynamics</title><style>
*{{box-sizing:border-box}} body{{margin:0;background:#f6f3eb;color:#232b32;font:16px/1.55 system-ui,sans-serif}} main{{max-width:920px;margin:auto;padding:clamp(16px,4vw,48px)}} h1,h2{{font-family:Georgia,serif;line-height:1.2}} section{{background:#fff;border:1px solid #d5d4cc;border-radius:12px;padding:clamp(12px,3vw,24px);margin:18px 0}} .summary{{display:flex;flex-wrap:wrap;gap:12px 32px}} .summary strong{{display:block;font-size:1.5rem}} svg{{width:100%;min-width:520px;height:auto;display:block;font:16px system-ui,sans-serif}} .chart-wrap,.table-wrap{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}} td,th{{padding:8px;text-align:right;border-bottom:1px solid #deded9}} caption{{text-align:left;font-weight:bold}} dd{{margin:0 0 12px;overflow-wrap:anywhere}} dt{{font-weight:bold}} :focus-visible{{outline:3px solid #315e8b;outline-offset:3px}} @media print{{body{{background:white}} section{{break-inside:avoid-page}}}}
</style></head><body><main><h1>UASZ-3000 dynamics</h1><p>{BOUNDARY}</p>
<section><div class="summary"><div>Word tokens<strong>{d['word_count']:,}</strong></div><div>Complete windows<strong>{n:,}</strong></div><div>Mean distinct dictionary forms<strong>{mean}</strong></div></div><p>{length_note}</p><p>Window: 3,000 consecutive word tokens. Step: one word. All tokens occupy positions; only dictionary forms contribute to the count.</p></section>
<section><h2>Vocabulary through the text</h2><p>Vertical scale: unique dictionary forms per window.</p>{graph}</section>
<section><h2>Reproducibility</h2><dl><dt>Schema / dynamics / vocabulary / normalization</dt><dd>{SCHEMA} / {escape(d['profile'])} / {escape(d['vocabulary_profile'])} / {escape(source['normalization_profile'])}</dd><dt>Dictionary profile</dt><dd>{escape(dep['profile'])}</dd><dt>Dictionary lexemes / normalized SHA-256</dt><dd>{dep['lexeme_count']} / {dep['normalized_lexemes_sha256']}</dd><dt>Raw source bytes / SHA-256</dt><dd>{source['byte_count']} / {source['raw_sha256']}</dd><dt>Normalized characters / SHA-256</dt><dd>{source['normalized_character_count']} / {source['normalized_sha256']}</dd></dl><p>No source prose or dictionary words embedded. Keep the report private if its fingerprints or profile label are sensitive.</p></section></main></body></html>
'''


def render_csv(report: dict) -> str:
    """Export the freshly built exact series and its evidence, without source words."""
    import io

    output = io.StringIO(newline="")
    _write_csv(report, output)
    return output.getvalue()


def _write_csv(report: dict, output: TextIO) -> None:
    """Write canonical CSV rows to an already opened text stream."""
    import csv

    from .csv_safety import safe_csv_text

    d, source = report["dynamics"], report["source"]
    dep, size = d["dictionary_dependency"], d["window_size_words"]
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(("record", "field", "value", "unit",
                     "start_word_index", "end_word_index_exclusive"))

    def meta(field, value, unit=""):
        if isinstance(value, str):
            value = safe_csv_text(value)
        writer.writerow(("metadata", field, value, unit, "", ""))

    for field, value in (
        ("csv_schema", "scriptorium-uasz-series-csv-v1"),
        ("report_schema", report["schema_version"]),
        ("scientific_boundary", report["scientific_boundary"]),
        ("compatibility", d["compatibility"]),
        ("dynamics_profile", d["profile"]),
        ("vocabulary_profile", d["vocabulary_profile"]),
        ("normalization_profile", source["normalization_profile"]),
        ("dictionary_profile", dep["profile"]),
        ("dictionary_normalized_sha256", dep["normalized_lexemes_sha256"]),
        ("raw_source_sha256", source["raw_sha256"]),
        ("normalized_source_sha256", source["normalized_sha256"]),
        ("source_text_embedded", "false"),
        ("index_policy", "zero-based half-open word-token intervals"),
        ("status", "OBSERVED" if d["window_count"] else "INSUFFICIENT_TOKENS"),
    ):
        meta(field, value)
    for field, value, unit in (
        ("dictionary_lexeme_count", dep["lexeme_count"], "forms"),
        ("source_byte_count", source["byte_count"], "bytes"),
        ("normalized_character_count", source["normalized_character_count"], "characters"),
        ("calibration_threshold_characters",
         report["representativeness"]["calibration_threshold_characters"], "characters"),
        ("word_count", d["word_count"], "words"),
        ("window_size_words", size, "words"),
        ("step_words", d["step_words"], "words"),
        ("window_count", d["window_count"], "windows"),
        ("mean", d["mean"], "unique_dictionary_forms/window"),
    ):
        meta(field, value, unit)
    meta("meets_length_threshold",
         "true" if report["representativeness"]["meets_length_threshold"] else "false")
    meta("representativeness_note", report["representativeness"]["note"])
    for start, count in enumerate(d["counts"]):
        writer.writerow(("window", "distinct_dictionary_forms", count,
                         "forms", start, start + size))


def _check_csv(report: dict, path: Path) -> None:
    """Compare canonical UTF-8 rows without buffering or parsing the saved file."""
    label = "saved UASZ CSV"
    if path.is_symlink():
        raise LocalInputError(f"{label} must be a regular, non-symlink file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise LocalInputError(f"{label} cannot be opened as a regular file") from exc
    mismatch = "saved UASZ CSV differs from current analyzer replay"
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise LocalInputError(f"{label} must be a regular file")
        with os.fdopen(fd, "rb") as handle:
            fd = -1

            class Comparator(io.TextIOBase):
                def write(self, row: str) -> int:
                    expected = row.encode("utf-8")
                    if handle.read(len(expected)) != expected:
                        raise LocalInputError(mismatch)
                    return len(row)

            _write_csv(report, Comparator())
            if handle.read(1):
                raise LocalInputError(mismatch)
    finally:
        if fd != -1:
            os.close(fd)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report inferred UASZ-3000 dynamics locally, without source prose.")
    parser.add_argument("text", type=Path, help="UTF-8 manuscript, local EPUB, or - for piped UTF-8 stdin")
    parser.add_argument("--input-kind", choices=("text", "epub"), default="text",
                        help="Explicit input type; EPUB identity is its extracted UTF-8 body")
    parser.add_argument("--dictionary", type=Path, required=True, help="UTF-8 dictionary, one word per line")
    parser.add_argument("--dictionary-profile", required=True, help="nonempty dictionary identity")
    parser.add_argument("--format", choices=("json", "html", "csv"), default="json")
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--output", type=Path, help="new local destination; never overwrite")
    destination.add_argument("--check", type=Path, help="verify exact saved canonical JSON or CSV against current inputs")
    args = parser.parse_args(argv)
    if args.check is not None and args.format == "html":
        parser.error("--check requires JSON or CSV format")
    if args.input_kind == "epub" and str(args.text) == "-":
        parser.error("EPUB input requires a local regular file; stdin is UTF-8 text only")
    try:
        if args.input_kind == "epub":
            raw, _ = extract_epub(
                _read_bounded_regular_file(args.text, MAX_ARCHIVE_BYTES, "EPUB")
            )
        else:
            raw = (_read_bounded_stdin(MAX_ANALYSIS_BYTES) if str(args.text) == "-" else
                   _read_bounded_regular_file(args.text, MAX_ANALYSIS_BYTES, "manuscript"))
        words = _read_bounded_regular_file(args.dictionary, MAX_DICTIONARY_BYTES, "dictionary")
        try:
            dictionary = words.decode("utf-8").splitlines()
        except UnicodeDecodeError:
            raise LocalInputError("dictionary must be UTF-8") from None
        if args.format == "csv" and (args.output is not None or args.check is not None):
            # Metadata precedes rows in the canonical CSV. Consume the rolling
            # series once, then replay only derived counts from a private spool.
            with tempfile.TemporaryFile(mode="w+b") as spool:
                report = _build_report(
                    raw, dictionary, args.dictionary_profile,
                    collect_counts=lambda series: _spool_window_counts(series, spool),
                )
                if args.check is not None:
                    _check_csv(report, args.check)
                    print("PASS: exact UASZ CSV replay (current analyzer only; not FantLab parity).")
                else:
                    _write_new_with(args.output, lambda handle: _write_csv(report, handle))
            return 0
        report = build_report(raw, dictionary, args.dictionary_profile)
        if args.format == "csv":
            rendered = render_csv(report)
        elif args.format == "html":
            rendered = render_html(report)
        else:
            rendered = json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
        if args.check is not None:
            # Bound the untrusted file by the actual canonical replay size. Never
            # parse or echo saved report content, and never write during a check.
            expected = rendered.encode("utf-8")
            saved = _read_bounded_regular_file(args.check, len(expected), "saved UASZ report")
            if saved != expected:
                raise LocalInputError("saved UASZ report differs from current analyzer replay")
            print("PASS: exact UASZ JSON replay (current analyzer only; not FantLab parity).")
        elif args.output is None:
            if args.format == "csv":
                from .csv_safety import write_csv_stdout
                write_csv_stdout(rendered)
            else:
                print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except LocalInputError as exc:
        parser.error(str(exc))
    except EpubError:
        parser.error("invalid or unsupported local EPUB")
    except UnicodeDecodeError:
        parser.error("manuscript must be UTF-8")
    except (OSError, UnicodeError, TypeError, ValueError):
        parser.error("unable to analyze local inputs or create the report")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
