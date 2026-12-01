"""Bounded Perelman PDF extractor disagreement; never a qualification receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .local_pdf_preflight import PdfPreflightFailure, file_identity, _run, _version
from .pdf_warning_inventory import warning_classes
from .petersburg_ocr_sample import canonical, distance

CARRIER = {"byte_count": 28168847, "sha256": "3d87d22a42ad949654265e066f81211d7831e32c8b62b96c967cd4cd33e7ed61"}
PAGES = (59, 109, 159, 202, 203)
WARNED = (59, 109, 159)
FONT_CLASS = "SYNTAX_WARNING/FONT_ATTRIBUTES"
MAX_CANONICAL = 10000
MUPDF_VERSION = "1.23.10"
ICC_STDERR = b"warning: ICC support is not available\n"
ICC_CLASS = "MUPDF_ICC_UNAVAILABLE_CONTROL_MATCH"


class ComparisonFailure(ValueError):
    """Closed diagnostic fields only; never expose subprocess output or path."""

    def __init__(self, stage, reason, *, engine=None, physical_page=None,
                 exit_code=None, stderr_present=None, warning_counts=None):
        super().__init__("extractor comparison refused")
        self.diagnostic = {
            "stage": stage, "reason": reason, "engine": engine,
            "physical_page": physical_page, "exit_code": exit_code,
            "stderr_present": stderr_present, "warning_classes": warning_counts,
        }


def process(args):
    return subprocess.run(args, capture_output=True, check=False, timeout=90,
                          env={**os.environ, "LC_ALL": "C"})


def bounded_process(args, *, stage, engine, physical_page=None):
    try:
        return process(args)
    except subprocess.TimeoutExpired as exc:
        raise ComparisonFailure(
            stage, "TIMEOUT", engine=engine, physical_page=physical_page,
            stderr_present=None if exc.stderr is None else bool(exc.stderr),
            warning_counts=None if exc.stderr is None else dict(warning_classes(exc.stderr)),
        ) from None
    except OSError:
        raise ComparisonFailure(stage, "EXECUTION_ERROR", engine=engine,
                                physical_page=physical_page) from None


def strict_call(fn, *args, stage, engine=None, **kwargs):
    """Reuse strict Poppler checks without forwarding arbitrary error messages."""
    try:
        return fn(*args, **kwargs)
    except PdfPreflightFailure as exc:
        d = exc.diagnostic
        reason = d["reason"]
        if reason not in {
            "INVALID_SIGNATURE", "BYTE_CAP", "TIMEOUT", "EXECUTION_ERROR",
            "NONZERO_EXIT", "STDERR_WARNING", "INVALID_UTF8", "UNRECOGNIZED_VERSION",
        }:
            reason = "UNCLASSIFIED_STRICT_FAILURE"
        raise ComparisonFailure(stage, reason, engine=engine,
                                exit_code=d["exit_code"],
                                stderr_present=d["stderr_present"]) from None
    except OSError:
        raise ComparisonFailure(stage, "READ_ERROR", engine=engine) from None


def control_pdf_bytes() -> bytes:
    stream = b'BT /F1 12 Tf 20 40 Td (Control text) Tj ET\n'
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
        b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
        b'<< /Length %d >>\nstream\n' % len(stream) + stream + b'endstream',
    ]
    pdf = bytearray(b'%PDF-1.4\n')
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(b'%d 0 obj\n' % i + obj + b'\nendobj\n')
    xref = len(pdf)
    pdf.extend(b'xref\n0 6\n0000000000 65535 f \n')
    for offset in offsets:
        pdf.extend(b'%010d 00000 n \n' % offset)
    pdf.extend(b'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % xref)
    return bytes(pdf)

def verify_mupdf_control() -> dict:
    """Fresh synthetic control after exact version probe; no source or stderr output."""
    try:
        with tempfile.TemporaryDirectory() as temp:
            control = Path(temp) / "control.pdf"
            control.write_bytes(control_pdf_bytes())
            result = bounded_process(
                ["mutool", "draw", "-q", "-F", "txt", str(control), "1"],
                stage="warning_control", engine="mupdf",
            )
    except OSError:
        raise ComparisonFailure("warning_control", "EXECUTION_ERROR", engine="mupdf") from None
    if (result.returncode != 0 or result.stderr != ICC_STDERR
            or b" ".join(result.stdout.split()) != b"Control text"):
        raise ComparisonFailure(
            "warning_control", "CONTROL_MISMATCH", engine="mupdf",
            exit_code=result.returncode, stderr_present=bool(result.stderr),
            warning_counts=dict(warning_classes(result.stderr)),
        )
    return {"synthetic_text_exact": True, "exact_sole_icc_warning": True,
            "exit_code": 0, "version": MUPDF_VERSION}


def extract(path: Path, page: int, engine: str, *, icc_control_verified: bool = False) -> tuple[str, dict]:
    if type(page) is not int or page not in PAGES:
        raise ComparisonFailure("scope", "PAGE_OUTSIDE_SCOPE")
    if engine == "poppler":
        args = ["pdftotext", "-f", str(page), "-l", str(page), "-enc", "UTF-8",
                "-nopgbrk", str(path), "-"]
    elif engine == "mupdf":
        args = ["mutool", "draw", "-q", "-F", "txt", str(path), str(page)]
    else:
        raise ComparisonFailure("scope", "UNKNOWN_ENGINE")
    result = bounded_process(args, stage="extraction", engine=engine, physical_page=page)
    observed = dict(warning_classes(result.stderr))

    def failure(reason):
        return ComparisonFailure(
            "extraction", reason, engine=engine, physical_page=page,
            exit_code=result.returncode, stderr_present=bool(result.stderr),
            warning_counts=observed,
        )

    if result.returncode:
        raise failure("NONZERO_EXIT")
    expected = {FONT_CLASS: 15} if engine == "poppler" and page in WARNED else {}
    if engine == "mupdf" and icc_control_verified is True:
        if result.stderr != ICC_STDERR:
            raise failure("WARNING_SURFACE_MISMATCH")
        observed = {ICC_CLASS: 1}
    elif observed != expected:
        raise failure("WARNING_SURFACE_MISMATCH")
    try:
        raw = result.stdout.decode("utf-8", errors="strict")
    except UnicodeError:
        raise failure("INVALID_UTF8") from None
    normalized = canonical(raw)
    if len(normalized) > MAX_CANONICAL:
        raise failure("SIZE_CAP")
    return normalized, {"raw_codepoints": len(raw), "canonical_codepoints": len(normalized),
                        "non_whitespace_codepoints": sum(not c.isspace() for c in raw),
                        "whitespace_tokens": len(normalized.split()), "warning_classes": observed,
                        "raw_sha256": hashlib.sha256(result.stdout).hexdigest()}


def compare_page(path: Path, page: int, *, icc_control_verified: bool = False) -> dict:
    a, am = extract(path, page, "poppler")
    b, bm = extract(path, page, "mupdf", icc_control_verified=icc_control_verified)
    return {"physical_page": page, "scope": "OBSERVED_INTERIOR_FOLIO" if page in WARNED else "QUIET_CONTROL",
            "poppler": am, "mupdf": bm,
            "agreement": "BOTH_EMPTY" if not a and not b else "CANONICAL_EQUAL" if a == b else "CANONICAL_DIFFERS",
            "between_extractor_character_edits": distance(a, b),
            "between_extractor_word_edits": distance(a.split(), b.split()),
            "reference_status": "NOT_RUN", "reference_errors": None}


def compare(path: Path) -> dict:
    try:
        path = path.resolve(strict=True)
    except OSError:
        raise ComparisonFailure("carrier_identity", "PATH_UNAVAILABLE") from None
    if strict_call(file_identity, path, stage="carrier_identity") != CARRIER:
        raise ComparisonFailure("carrier_identity", "IDENTITY_MISMATCH")
    versions = {}
    for tool in ("pdfinfo", "pdftotext"):
        versions[tool] = strict_call(_version, tool, stage="tool_version", engine=tool)
        if versions[tool] != "24.02.0":
            raise ComparisonFailure("tool_version", "VERSION_MISMATCH", engine=tool)
    info = strict_call(_run, ["pdfinfo", str(path)], stage="metadata", engine="pdfinfo",
                       tool_version=versions["pdfinfo"])
    if re.findall(r"(?m)^Pages:[ \t]*([1-9][0-9]*)[ \t]*$", info) != ["223"]:
        raise ComparisonFailure("metadata", "PAGE_COUNT_MISMATCH", engine="pdfinfo")
    if re.findall(r"(?m)^Encrypted:[ \t]*(.*)$", info) != ["no"]:
        raise ComparisonFailure("metadata", "ENCRYPTION_GATE", engine="pdfinfo")
    v = bounded_process(["mutool", "-v"], stage="tool_version", engine="mupdf")
    if v.returncode:
        raise ComparisonFailure("tool_version", "NONZERO_EXIT", engine="mupdf",
                                exit_code=v.returncode, stderr_present=bool(v.stderr))
    if not re.fullmatch(rb"(?:mutool|MuPDF) version 1\.23\.10\s*", v.stdout + v.stderr):
        raise ComparisonFailure("tool_version", "VERSION_MISMATCH", engine="mupdf",
                                exit_code=v.returncode, stderr_present=bool(v.stderr))
    versions["mutool"] = MUPDF_VERSION
    control = verify_mupdf_control()
    rows = [compare_page(path, page, icc_control_verified=True) for page in PAGES]
    if strict_call(file_identity, path, stage="carrier_recheck") != CARRIER:
        raise ComparisonFailure("carrier_recheck", "CARRIER_CHANGED")
    return {"schema": "scriptorium-perelman-extractor-disagreement-v1", "source_free": True,
            "carrier": CARRIER, "tool_versions": versions, "physical_page_count": 223,
            "mupdf_warning_control": control,
            "comparison": "NFC_WHITESPACE_COLLAPSE_CASE_ORTHOGRAPHY_PUNCTUATION_PRESERVED",
            "pages": rows, "accuracy_status": "NOT_RUN", "strict_text_layer_qualification": "NOT_QUALIFIED",
            "extraction_strategy": "NOT_RUN", "literary_body_frozen": False,
            "minimum_300k_proved_from_frozen_body": False, "rights_independently_verified": False,
            "ocr_correctness_verified": False, "admitted_for_calibration": False,
            "fantlab_source_edition_match": "unknown", "m2_parity_admissible": False}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args(argv)
    try:
        receipt = compare(args.pdf)
    except ComparisonFailure as exc:
        parser.exit(2, "Extractor comparison refused; no receipt generated. "
                    + json.dumps(exc.diagnostic, sort_keys=True) + "\n")
    except (ValueError, OSError):
        parser.exit(2, "Extractor comparison refused; no receipt generated. "
                    + json.dumps({"stage": "unclassified", "reason": "UNCLASSIFIED_FAILURE"}) + "\n")
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
