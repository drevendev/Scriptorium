"""Partition exact #724 inventory counts into provisional navigation ranges.

Counts are raw extractor output, not literary body lengths or OCR accuracy.
No prose, scans, or page-level lexical data are emitted.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path


# Exact source-free JSON members independently checked against the provider ZIP digests.
PINS = {
    6: (15918062713, "82e514d978f68c0b833e429a33f1357c3d7f2343c8a982b9fe67316e560bf350",
        "5e1c9dc076058a206ec6353ebb08c9004dccd73460c0ea366358646598b4f4c1",
        "f46af7efef0c8a92c804ef9de5585f03e112170ffc65cacea6efbf310e2b034f", 406, 5571331),
    7: (15917659741, "3b437250ddcf74752b28be4dc85355b70f5d287d94e4176222489f78c426fa13",
        "8dea2ab95b9b83e6a035a962edd699bf7a23793258316088e89cd62a1bb5c23f",
        "75b25fb74f3bdeddc35707d9eef97bd1e33b7a0b699d85b0f8581d16ef7bc4a2", 576, 5571332),
}
RANGES = {
    6: (("leading", 1, 11), ("journey_candidate", 12, 403), ("trailing", 404, 406)),
    7: (("leading", 1, 13), ("journey_candidate", 14, 534),
        ("retrospective_candidate", 535, 573), ("trailing", 574, 576)),
}


def partition(rows, ranges, page_count):
    """Exhaustive disjoint page partition; do not silently drop empty pages."""
    expected = list(range(1, page_count + 1))
    if [row["physical_page"] for row in rows] != expected:
        raise ValueError("PAGE_SEQUENCE_MISMATCH")
    if [page for _, lo, hi in ranges for page in range(lo, hi + 1)] != expected:
        raise ValueError("RANGE_PARTITION_MISMATCH")
    for row in rows:
        b, c, n = (row[key] for key in ("utf8_bytes", "codepoints", "nonwhitespace_codepoints"))
        if any(type(x) is not int for x in (b, c, n)) or not 0 <= n <= c <= b <= 4 * c:
            raise ValueError("INVALID_PAGE_COUNTS")
    return [dict(scope=label, first_physical_page=lo, last_physical_page=hi,
                 physical_pages=hi - lo + 1,
                 codepoints=sum(r["codepoints"] for r in rows[lo - 1:hi]),
                 nonwhitespace_codepoints=sum(r["nonwhitespace_codepoints"] for r in rows[lo - 1:hi]),
                 pages_with_nonwhitespace_output=sum(r["nonwhitespace_codepoints"] > 0 for r in rows[lo - 1:hi]))
            for label, lo, hi in ranges]


def summarize(raw: bytes, volume: int):
    artifact, archive_hash, member_hash, carrier_hash, count, index_oldid = PINS[volume]
    if sha256(raw).hexdigest() != member_hash:
        raise ValueError("INVENTORY_DIGEST_MISMATCH")
    data = json.loads(raw)
    if (data["schema"] != "scriptorium-pallada-1912-djvu-inventory-v1"
            or data["volume"] != volume or data["carrier"]["sha256"] != carrier_hash
            or data["carrier"]["physical_pages"] != count
            or data["source_text_included"] is not False):
        raise ValueError("INVENTORY_IDENTITY_MISMATCH")
    scopes = partition(data["pages"], RANGES[volume], count)
    for key, original in (("codepoints", "total_extracted_codepoints"),
                          ("nonwhitespace_codepoints", "total_extracted_nonwhitespace_codepoints"),
                          ("pages_with_nonwhitespace_output", "pages_with_nonwhitespace_output")):
        if sum(row[key] for row in scopes) != data[original]:
            raise ValueError("INVENTORY_TOTAL_MISMATCH")
    return dict(volume=volume, inventory_artifact_id=artifact, inventory_zip_sha256=archive_hash,
                inventory_json_sha256=member_hash, carrier_sha256=carrier_hash,
                wikisource_index_oldid=index_oldid, scopes=scopes)


def build_receipt(volume6: bytes, volume7: bytes):
    volumes = [summarize(volume6, 6), summarize(volume7, 7)]
    return {
        "schema": "scriptorium-pallada-1912-provisional-page-scopes-v1",
        "inventory_run_id": 47486013373,
        "inventory_head": "298791adddf525f00f8012c89c1357b0708bf3ef",
        "volumes": volumes,
        "journey_candidate_raw_codepoints": sum(row["codepoints"] for v in volumes for row in v["scopes"] if row["scope"] == "journey_candidate"),
        "retrospective_candidate_raw_codepoints": volumes[1]["scopes"][2]["codepoints"],
        "scope_basis": "navigation ranges only; not verified literary cuts",
        "opening_visual_observations": [
            {"volume": 6, "physical_page": 12, "printed_page": 1, "wikisource_page_oldid": 2314221,
             "observed_sections": ["chapter_heading", "chapter_synopsis", "separator", "narrative", "imprint_footer"]},
            {"volume": 6, "physical_page": 13, "printed_page": 2, "wikisource_page_oldid": 2314223,
             "observed_sections": ["folio_header", "narrative"]},
        ],
        "visual_evidence": "public carrier thumbnails inspected; thumbnail bytes not bound to exact DjVu digest",
        "remaining_print_boundaries": "NOT_VERIFIED",
        "body_selection": "NOT_RUN",
        "reference_accuracy": "NOT_RUN",
        "edition_rights_qualification": "NOT_RUN",
        "minimum_300k_from_body": "NOT_RUN",
        "admitted_for_calibration": False,
        "fantlab_source_edition_match": "unknown",
        "m2_parity_admissible": False,
        "source_text_included": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume6", type=Path)
    parser.add_argument("volume7", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = build_receipt(args.volume6.read_bytes(), args.volume7.read_bytes())
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2)
            handle.write("\n")
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(2, "Provisional scope replay refused\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
