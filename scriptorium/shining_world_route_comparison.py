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


def compare_chapter(continuous: bytes, individual: bytes) -> dict:
    """Keep exact input hashes and separately compare collapsed whitespace.

    Residual spans bound all differences; they are not edit-distance counts.
    No punctuation, digits, or tag-like strings are removed.
    """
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
    }


def compare_directories(continuous: Path, individual: Path) -> dict:
    """Require both complete ordered inventories, named 01.txt through 34.txt."""
    names = [f"{n:02d}.txt" for n in range(1, CHAPTER_COUNT + 1)]
    expected = set(names)
    for directory in (continuous, individual):
        if {path.name for path in directory.iterdir()} != expected:
            raise ValueError("CHAPTER_INVENTORY")
    rows = []
    for ordinal, name in enumerate(names, 1):
        inputs = []
        for directory in (continuous, individual):
            path = directory / name
            if not path.is_file() or path.is_symlink():
                raise ValueError("CHAPTER_FILE")
            with path.open("rb") as stream:
                inputs.append(stream.read(MAX_BYTES + 1))
        rows.append({"ordinal": ordinal, **compare_chapter(*inputs)})
    return {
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("continuous", type=Path)
    parser.add_argument("individual", type=Path)
    args = parser.parse_args()
    try:
        report = compare_directories(args.continuous, args.individual)
    except (OSError, ValueError):
        parser.exit(2, "Chapter projection comparison refused.\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
