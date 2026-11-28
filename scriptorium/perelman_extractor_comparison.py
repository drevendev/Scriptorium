"""Bounded Perelman PDF extractor disagreement; never a qualification receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from .local_pdf_preflight import file_identity, _run, _version
from .pdf_warning_inventory import warning_classes
from .petersburg_ocr_sample import canonical, distance

CARRIER = {"byte_count": 28168847, "sha256": "3d87d22a42ad949654265e066f81211d7831e32c8b62b96c967cd4cd33e7ed61"}
PAGES = (59, 109, 159, 202, 203)
WARNED = (59, 109, 159)
FONT_CLASS = "SYNTAX_WARNING/FONT_ATTRIBUTES"
MAX_CANONICAL = 10000


def process(args):
    try:
        return subprocess.run(args, capture_output=True, check=False, timeout=90,
                              env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("extractor invocation failed") from None


def extract(path: Path, page: int, engine: str) -> tuple[str, dict]:
    if type(page) is not int or page not in PAGES:
        raise ValueError("page outside pinned diagnostic scope")
    if engine == "poppler":
        args = ["pdftotext", "-f", str(page), "-l", str(page), "-enc", "UTF-8",
                "-nopgbrk", str(path), "-"]
    elif engine == "mupdf":
        args = ["mutool", "draw", "-q", "-F", "txt", str(path), str(page)]
    else:
        raise ValueError("unknown extractor")
    result = process(args)
    if result.returncode:
        raise ValueError("extractor nonzero exit")
    expected = {FONT_CLASS: 15} if engine == "poppler" and page in WARNED else {}
    observed = dict(warning_classes(result.stderr))
    if observed != expected:
        raise ValueError("unexpected diagnostic warning surface")
    try:
        raw = result.stdout.decode("utf-8", errors="strict")
    except UnicodeError:
        raise ValueError("invalid UTF-8 extraction") from None
    normalized = canonical(raw)
    if len(normalized) > MAX_CANONICAL:
        raise ValueError("bounded comparison size exceeded")
    return normalized, {"raw_codepoints": len(raw), "canonical_codepoints": len(normalized),
                        "non_whitespace_codepoints": sum(not c.isspace() for c in raw),
                        "whitespace_tokens": len(normalized.split()), "warning_classes": observed,
                        "raw_sha256": hashlib.sha256(result.stdout).hexdigest()}


def compare_page(path: Path, page: int) -> dict:
    a, am = extract(path, page, "poppler")
    b, bm = extract(path, page, "mupdf")
    return {"physical_page": page, "scope": "OBSERVED_INTERIOR_FOLIO" if page in WARNED else "QUIET_CONTROL",
            "poppler": am, "mupdf": bm,
            "agreement": "BOTH_EMPTY" if not a and not b else "CANONICAL_EQUAL" if a == b else "CANONICAL_DIFFERS",
            "between_extractor_character_edits": distance(a, b),
            "between_extractor_word_edits": distance(a.split(), b.split()),
            "reference_status": "NOT_RUN", "reference_errors": None}


def compare(path: Path) -> dict:
    path = path.resolve(strict=True)
    if file_identity(path) != CARRIER:
        raise ValueError("carrier identity mismatch")
    versions = {tool: _version(tool) for tool in ("pdfinfo", "pdftotext")}
    if versions != {"pdfinfo": "24.02.0", "pdftotext": "24.02.0"}:
        raise ValueError("Poppler version drift")
    info = _run(["pdfinfo", str(path)], tool_version=versions["pdfinfo"])
    if (re.findall(r"(?m)^Pages:[ \t]*([1-9][0-9]*)[ \t]*$", info) != ["223"]
            or re.findall(r"(?m)^Encrypted:[ \t]*(.*)$", info) != ["no"]):
        raise ValueError("carrier page-count or encryption gate failed")
    v = process(["mutool", "-v"])
    if v.returncode or not re.fullmatch(rb"(?:mutool|MuPDF) version 1\.23\.10\s*", v.stdout + v.stderr):
        raise ValueError("MuPDF version drift")
    versions["mutool"] = "1.23.10"
    rows = [compare_page(path, page) for page in PAGES]
    if file_identity(path) != CARRIER:
        raise ValueError("carrier changed")
    return {"schema": "scriptorium-perelman-extractor-disagreement-v1", "source_free": True,
            "carrier": CARRIER, "tool_versions": versions, "physical_page_count": 223,
            "comparison": "NFC_WHITESPACE_COLLAPSE_CASE_ORTHOGRAPHY_PUNCTUATION_PRESERVED",
            "pages": rows, "accuracy_status": "NOT_RUN", "strict_text_layer_qualification": "NOT_QUALIFIED",
            "extraction_strategy": "NOT_RUN", "literary_body_frozen": False,
            "minimum_300k_proved_from_frozen_body": False, "rights_independently_verified": False,
            "ocr_correctness_verified": False, "admitted_for_calibration": False,
            "fantlab_source_edition_match": "unknown", "m2_parity_admissible": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    try:
        receipt = compare(args.pdf)
    except (ValueError, OSError):
        parser.exit(2, "Extractor comparison refused; no receipt generated.\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
