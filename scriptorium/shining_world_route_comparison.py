"""Compare explicitly scoped RVB 1980 chapter projections, without publishing prose.

Input files are UTF-8 chapter bodies, not HTML. The caller must independently
establish extraction boundaries and provenance; this is not corpus admission.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path


MAX_BYTES = 2 * 1024 * 1024
CHAPTER_COUNT = 34
CORPUS_MIN_CHARS = 300_000


def compare_chapter(continuous: bytes, individual: bytes) -> dict:
    """Keep exact input hashes and separately compare collapsed whitespace.

    Residual spans bound all differences; they are not edit-distance counts.
    No punctuation, digits, or tag-like strings are removed.
    """
    row, _, _ = _compare_chapter(continuous, individual)
    return row


def _compare_chapter(continuous: bytes, individual: bytes) -> tuple[dict, str, str]:
    if any(not 0 < len(raw) <= MAX_BYTES for raw in (continuous, individual)):
        raise ValueError("CHAPTER_SIZE")
    try:
        left, right = (" ".join(raw.decode("utf-8").split())
                       for raw in (continuous, individual))
    except UnicodeDecodeError:
        raise ValueError("CHAPTER_ENCODING") from None
    if not left or not right:
        raise ValueError("EMPTY_CHAPTER")
    prefix = 0
    limit = min(len(left), len(right))
    while prefix < limit and left[prefix] == right[prefix]:
        prefix += 1
    suffix = 0
    while suffix < limit - prefix and left[-suffix - 1] == right[-suffix - 1]:
        suffix += 1
    return {
        "status": ("EXACT_BYTES" if continuous == individual else
                   "WHITESPACE_EQUIVALENT" if left == right else "DIFFERS"),
        "continuous_projection_sha256": sha256(continuous).hexdigest(),
        "individual_projection_sha256": sha256(individual).hexdigest(),
        "continuous_projection_bytes": len(continuous),
        "individual_projection_bytes": len(individual),
        "continuous_collapsed_chars": len(left),
        "individual_collapsed_chars": len(right),
        "common_prefix_chars": prefix,
        "common_suffix_chars": suffix,
        "continuous_residual_span_chars": len(left) - prefix - suffix,
        "individual_residual_span_chars": len(right) - prefix - suffix,
    }, left, right


def _literal_tail_diagnostic(left: str, right: str) -> dict:
    """Test the observed II.I hypothesis on collapsed projections, never edit inputs."""
    tail = "/span>"
    counts = (left.count(tail), right.count(tail))
    start = left.find(tail)
    before_period = start >= 0 and left[start + len(tail):].startswith(".")
    if left == right:
        status = "NO_COLLAPSED_DIFFERENCE"
    elif (counts == (1, 0) and before_period
          and left[:start] + left[start + len(tail):] == right):
        status = "MATCHES_SINGLE_LITERAL_DELETION"
    else:
        status = "UNEXPLAINED_DIFFERENCE"
    return {
        "ordinal": 17,
        "scope": "COLLAPSED_PROJECTIONS_ONLY",
        "status": status,
        "continuous_literal_count": counts[0],
        "individual_literal_count": counts[1],
        "continuous_first_literal_before_period": before_period,
    }


def compare_directories(continuous: Path, individual: Path, *, route_summary: bool = False,
                        tail_diagnostic: bool = False) -> dict:
    """Require both complete ordered inventories, named 01.txt through 34.txt."""
    names = [f"{n:02d}.txt" for n in range(1, CHAPTER_COUNT + 1)]
    expected = set(names)
    for directory in (continuous, individual):
        if {path.name for path in directory.iterdir()} != expected:
            raise ValueError("CHAPTER_INVENTORY")
    route_summary = route_summary or tail_diagnostic
    tail_result = None
    rows = []
    digests = [sha256(), sha256()]
    lengths = [0, 0]
    for ordinal, name in enumerate(names, 1):
        inputs = []
        for directory in (continuous, individual):
            path = directory / name
            if not path.is_file() or path.is_symlink():
                raise ValueError("CHAPTER_FILE")
            with path.open("rb") as stream:
                inputs.append(stream.read(MAX_BYTES + 1))
        row, left, right = _compare_chapter(*inputs)
        rows.append({"ordinal": ordinal, **row})
        if tail_diagnostic and ordinal == 17:
            tail_result = _literal_tail_diagnostic(left, right)
        if route_summary:
            for i, body in enumerate((left, right)):
                if ordinal > 1:
                    digests[i].update(b" ")
                    lengths[i] += 1
                digests[i].update(body.encode("utf-8"))
                lengths[i] += len(body)
    report = {
        "schema": "scriptorium-shining-world-route-comparison-v1",
        "input_scope": "CALLER_SCOPED_UTF8_PROJECTIONS",
        "source_identity": "NOT_VERIFIED",
        "rights": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN",
        "normalization": "unicode-whitespace-collapse-only",
        "chapter_count": len(rows),
        "status_counts": {status: sum(row["status"] == status for row in rows)
                          for status in ("EXACT_BYTES", "WHITESPACE_EQUIVALENT", "DIFFERS")},
        "chapters": rows,
    }
    if route_summary:
        report["schema"] = "scriptorium-shining-world-route-comparison-v2"
        report["route_summary"] = {
            "scope": "CALLER_SCOPED_JOINED_PROJECTIONS_ONLY",
            "join_policy": "one ASCII space between collapsed chapters in ordinal order",
            "threshold_chars_including_spaces": CORPUS_MIN_CHARS,
            "continuous_minus_individual_chars": lengths[0] - lengths[1],
            **{
                route: {
                    "joined_collapsed_chars": lengths[i],
                    "joined_collapsed_utf8_sha256": digests[i].hexdigest(),
                    "projection_meets_size_threshold": lengths[i] >= CORPUS_MIN_CHARS,
                }
                for i, route in enumerate(("continuous", "individual"))
            },
        }
    if tail_diagnostic:
        report["schema"] = "scriptorium-shining-world-route-comparison-v3"
        report["literal_tail_diagnostic"] = {
            **tail_result,
            "other_differing_chapter_count": sum(
                row["status"] == "DIFFERS" for row in rows if row["ordinal"] != 17
            ),
            "html_cause": "NOT_VERIFIED",
            "correction_applied": False,
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("continuous", type=Path)
    parser.add_argument("individual", type=Path)
    parser.add_argument("--route-summary", action="store_true",
                        help="Include v2 joined-projection size and digest diagnostics (not admission).")
    parser.add_argument("--tail-diagnostic", action="store_true",
                        help="Include v3 II.I literal-tail hypothesis and unchanged v2 route summary.")
    args = parser.parse_args()
    try:
        report = compare_directories(args.continuous, args.individual,
                                     route_summary=args.route_summary,
                                     tail_diagnostic=args.tail_diagnostic)
    except (OSError, ValueError):
        parser.exit(2, "Chapter projection comparison refused.\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
