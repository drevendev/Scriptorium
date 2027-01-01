"""Installed reader entry point; reuse canonical analysis and publication modules."""
from __future__ import annotations

import argparse
import importlib
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import sys

COMMANDS = {"batch": "scriptorium.batch", "analyze": "scriptorium.analyze", "verify": "scriptorium.verify", "epub": "scriptorium.epub", "compare": "scriptorium.compare", "metrics": "scriptorium.metric_catalog", "site": "scriptorium.site_renderer", "evidence": "scriptorium.benchmark_metric_matrix", "n-evidence": "scriptorium.native_n_evidence", "n-compare": "scriptorium.native_n_crosswork_cli", "n-four": "scriptorium.native_n_fourwork_cli", "word-gap": "scriptorium.word_gap", "punctuation-gap": "scriptorium.punctuation_gap", "word-boundaries": "scriptorium.boundary_probe", "voice": "scriptorium.voice_profile", "distinctives": "scriptorium.lexical_contrast", "lexical-windows": "scriptorium.lexical_windows", "uasz-dynamics": "scriptorium.uasz_report", "lexical-richness": "scriptorium.lexical_richness", "lexical-frequency": "scriptorium.lexical_frequency_bands", "lexical-pairs": "scriptorium.lexical_pairs_csv", "measured-pair": "scriptorium.measured_pair", "metric-neighbors": "scriptorium.measured_neighbors", "tags": "scriptorium.tag_profile", "cohort-weighting": "scriptorium.cohort_sensitivity"}
MAX_DIAGNOSTIC_BYTES = 8 * 1024 * 1024


def diagnostic_main(argv: list[str]) -> int:
    from .analyze import LocalInputError, _read_bounded_regular_file, _write_new
    from .frozen_diagnostic_report import _unique_keys, render_html

    parser = argparse.ArgumentParser(description="Read a curated frozen diagnostic without downloading a book.")
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--title")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        raw = _read_bounded_regular_file(args.artifact, MAX_DIAGNOSTIC_BYTES, "diagnostic")
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
        rendered = render_html(value, title=args.title)
        if args.output is None:
            print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except LocalInputError as exc:
        parser.error(str(exc))
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError):
        parser.error("unable to read the curated diagnostic or create the report")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--version"]:
        try:
            installed = version("scriptorium-reader")
        except PackageNotFoundError:
            installed = "source checkout (distribution version not recorded)"
        print(f"Scriptorium Reader {installed}; inferred/extension preview, not FantLab parity")
        return 0
    if not args or args[0] in {"-h", "--help"}:
        print("Scriptorium Reader — private text analysis and evidence-labelled literary reports")
        print("Usage: scriptorium <analyze|verify|epub|batch|compare|distinctives|lexical-windows|uasz-dynamics|lexical-richness|lexical-frequency|lexical-pairs|measured-pair|metric-neighbors|tags|cohort-weighting|metrics|diagnostic|evidence|n-evidence|n-compare|n-four|word-gap|punctuation-gap|word-boundaries|voice|site> [options]")
        print("  analyze     UTF-8 manuscript -> JSON, HTML, Markdown or CSV (29 metrics)")
        print("  verify      Replay private TXT/EPUB reports (--epub, --provenance; --json for CI)")
        print("  epub        Local EPUB XHTML spine -> JSON/HTML/CSV/Markdown and source-free identity")
        print("  batch       Explicit UTF-8 manifest -> private JSON/HTML reports and index")
        print("  compare     Two private JSON reports, --texts or --epubs -> HTML/JSON/CSV/Markdown")
        print("  distinctives Private TXT/EPUB pair or --report saved.json -> source-free lexical contrast")
        print("  lexical-windows  Private TXT/EPUB pair -> contiguous lexical richness (Markdown/JSON/CSV/HTML; --random-baseline)")
        print("  uasz-dynamics  Private UTF-8 text/EPUB + dictionary -> exact UASZ-3000 JSON/CSV or HTML chart; --check replays JSON, CSV or HTML")
        print("  lexical-richness  Private TXT/EPUB pair -> equal-token expected forms (Markdown/JSON/CSV/HTML)")
        print("  lexical-frequency  Private TXT/EPUB pair -> frequency bands (Markdown/JSON/CSV/HTML)")
        print("  lexical-pairs  Replay two reviewed public lexical comparisons as CSV, Markdown or HTML")
        print("  measured-pair  Compare any two of 11 pinned editions offline; --list shows keys")
        print("  metric-neighbors  Rank measured editions offline with corrected same-profile distances (JSON/Markdown/HTML/CSV)")
        print("  tags        Curated measured-edition tags or --report saved.json -> private profiles")
        print("  cohort-weighting  Eight measured originals: equal work vs author-group weights (JSON/HTML)")
        print("  metrics     Look up the 29 installed metric IDs, units and evidence (text/JSON)")
        print("  diagnostic  Curated historical diagnostic -> offline HTML")
        print("  evidence    Source-free FantLab metric deltas (requires repository checkout; M2 0/5)")
        print("  n-evidence  Retained native AOT/pylem N-only uncertainty bounds (M2 0/5)")
        print("  n-compare   Offline replay of two pinned AOT/pylem N-candidate shares (M2 0/5)")
        print("  n-four      Offline source-free four-work N comparison with provenance (M2 0/5)")
        print("  word-gap    Source-unmatched FantLab word-density and conditional length residual (M2 0/5)")
        print("  punctuation-gap  Offline fixed-event denominator sensitivity for three or six retained works, or Hyperboloid (not parity)")
        print("  word-boundaries  Private same-input word-boundary sensitivity (diagnostic only)")
        print("  voice       Source-bound M3 preview (2/3 authors) and four-/six-fold stress tests")
        print("  site        Build the canonical allow-listed site from a repository checkout")
        print("Run scriptorium <command> --help for command options.")
        return 0 if args else 2
    command, rest = args[0], args[1:]
    if command == "diagnostic":
        return diagnostic_main(rest)
    module = COMMANDS.get(command)
    if module is None:
        print("Unknown command. Run scriptorium --help.", file=sys.stderr)
        return 2
    return importlib.import_module(module).main(rest)
