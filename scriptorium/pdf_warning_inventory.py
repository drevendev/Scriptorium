"""Source-free Poppler warning inventory; not text-layer qualification."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess

from .local_pdf_preflight import MAX_COMPLETE_PAGES, file_identity, _run, _version

PREFIX = re.compile(rb"^(Syntax Warning|Syntax Error|Config Error|Command Line Error|I/O Error|Permission Error|Internal Error|Unimplemented Feature)(?: \([0-9]+\))?: ")
LABELS = (
    ("FONT_LOOKUP", rb"Couldn't find a font(?: to substitute)? for '[^'\r\n]*'(?:, subst is '[^'\r\n]*')?"),
    ("FONT_TAG", rb"Unknown font tag '[^'\r\n]*'"),
    ("FONT_SHOW", rb"No font in show(?:/space)?"),
    ("FONT_EMBEDDING", rb"Embedded font (?:file may be invalid|stream is missing its dictionary)"),
    ("FONT_ATTRIBUTES", rb"Invalid Font (?:Weight|Stretch)"),
    ("CHARACTER_COLLECTION", rb"Unknown character collection '[^'\r\n]*'"),
    ("CMAP_ENTRY", rb"(?:Invalid|Illegal) entry in (?:bfchar|bfrange|cidchar|cidrange) block in (?:ToUnicode )?CMap"),
    ("CMAP_LOOKUP", rb"(?:Couldn't find ToUnicode CMap file for '[^'\r\n]*'|Unknown CMap '[^'\r\n]*' for character collection '[^'\r\n]*')"),
    ("ANNOTATION_DESTINATION", rb"Bad annotation destination(?: position)?"),
    ("XREF", rb"(?:Couldn't read xref table|Invalid XRef entry [0-9]+|No valid XRef size in trailer)"),
    ("OBJECT_STREAM", rb"Invalid object stream"),
    ("ICC_PROFILE", rb"read ICCBased color space profile error"),
)


def warning_classes(stderr: bytes) -> Counter:
    """Emit fixed categories, never message text, parameters or offsets."""
    counts = Counter()
    for line in stderr.splitlines():
        if not line:
            continue
        match = PREFIX.match(line)
        if not match:
            counts["UNKNOWN_PROVIDER_LINE"] += 1
            continue
        severity = match.group(1).decode("ascii").upper().replace(" ", "_").replace("/", "")
        detail = line[match.end():]
        label = next((name for name, pattern in LABELS if re.fullmatch(pattern, detail)), "UNKNOWN_DETAIL")
        counts[f"{severity}/{label}"] += 1
    if stderr and not counts:
        counts["UNKNOWN_PROVIDER_LINE"] = 1
    return counts


def inventory(path: Path, expected_sha256: str, expected_page_count: int) -> dict:
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or type(expected_page_count) is not int or not 1 <= expected_page_count <= MAX_COMPLETE_PAGES:
        raise ValueError("invalid carrier pin")
    path = path.resolve(strict=True)
    if not path.is_file():
        raise ValueError("not a regular file")
    identity = file_identity(path)
    if identity["sha256"] != expected_sha256:
        raise ValueError("carrier pin mismatch")
    versions = {tool: _version(tool) for tool in ("pdfinfo", "pdftotext")}
    info = _run(["pdfinfo", str(path)], tool_version=versions["pdfinfo"])
    if re.findall(r"(?m)^Pages:[ \t]*([1-9][0-9]*)[ \t]*$", info) != [str(expected_page_count)]:
        raise ValueError("page count mismatch")
    rows, totals, class_pages = [], Counter(), defaultdict(list)
    for page in range(1, expected_page_count + 1):
        args = ["pdftotext", "-f", str(page), "-l", str(page), "-enc", "UTF-8", "-nopgbrk", str(path), "-"]
        try:
            proc = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                  check=False, timeout=30, env={**os.environ, "LC_ALL": "C"})
        except (subprocess.TimeoutExpired, OSError) as exc:
            rows.append({"physical_page": page, "status": "TIMEOUT" if isinstance(exc, subprocess.TimeoutExpired) else "EXECUTION_ERROR",
                         "exit_code": None, "classes": None})
            break
        counts = warning_classes(proc.stderr)
        totals.update(counts)
        for name in counts:
            class_pages[name].append(page)
        denied = any(name.startswith("PERMISSION_ERROR/") for name in counts)
        status = "NONZERO_EXIT" if proc.returncode else "PERMISSION_ERROR" if denied else "STDERR_PRESENT" if proc.stderr else "NO_STDERR"
        rows.append({"physical_page": page, "status": status, "exit_code": proc.returncode, "classes": dict(sorted(counts.items()))})
        if proc.returncode or denied:
            break
    if file_identity(path) != identity:
        raise ValueError("carrier changed")
    complete = len(rows) == expected_page_count and all(row["status"] in ("STDERR_PRESENT", "NO_STDERR") for row in rows)
    return {
        "version": "scriptorium-pdf-warning-inventory-v1", "source_free": True, "carrier": identity,
        "tool_versions": versions, "physical_page_count": expected_page_count, "attempted_pages": len(rows),
        "coverage": "ALL_PHYSICAL_PAGES" if complete else "PARTIAL",
        "pages": rows, "class_counts": dict(sorted(totals.items())),
        "class_physical_pages": dict(sorted(class_pages.items())),
        "pages_with_observed_stderr": sum(bool(row["classes"]) for row in rows),
        "strict_text_layer_qualification": "NOT_QUALIFIED_BY_DIAGNOSTIC",
        "extraction_strategy": "NOT_RUN", "literary_body_frozen": False,
        "minimum_300k_proved_from_frozen_body": False, "rights_independently_verified": False,
        "ocr_correctness_verified": False, "admitted_for_calibration": False,
        "m2_parity_admissible": False, "fantlab_source_edition_match": "unknown",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--expect-sha256", required=True)
    parser.add_argument("--expect-page-count", type=int, required=True)
    args = parser.parse_args()
    try:
        result = inventory(args.pdf, args.expect_sha256, args.expect_page_count)
    except (ValueError, OSError):
        parser.exit(2, "Warning inventory failed; no receipt generated.\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
