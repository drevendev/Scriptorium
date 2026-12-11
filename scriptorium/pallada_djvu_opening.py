"""Locate a cross-edition opening anchor without publishing any source text.

This is a diagnostic of the hidden layer, not a scan transcription or body cut.
"""
from hashlib import sha256
import re

CARRIER_SHA256 = "f46af7efef0c8a92c804ef9de5585f03e112170ffc65cacea6efbf310e2b034f"
ANCHOR_SHA256 = "6fdcb4c25fe7ecaa2cdb073d3d4500fd8fdaae67152e03af3fbcd000859d08d0"
ANCHOR_TOKENS = 8
REFERENCE = "https://feb-web.ru/feb/gonchar/texts/gs0/gs2/gs2-009-.htm?cmd=p"


def normalized_token(token):
    # Diagnostic comparison only: historical terminal hard sign, not internal ъ.
    return re.sub(r"(?<=[а-яёѣіѳѵ])ъ(?=[^\w]*$)", "", token.casefold())


def inspect_page(payload, page, anchor=ANCHOR_SHA256, width=ANCHOR_TOKENS, *, normalize=normalized_token):
    text = payload.decode("utf-8", errors="strict")
    tokens = list(re.finditer(r"\S+", text))
    matches = []
    for i in range(len(tokens) - width + 1):
        window = tokens[i:i + width]
        key = " ".join(normalize(m.group()) for m in window)
        if sha256(key.encode("utf-8")).hexdigest() != anchor:
            continue
        start, end = window[0].start(), window[-1].end()
        prefix = text[:start]
        matches.append({"start_codepoint": start, "end_codepoint_exclusive": end,
                        "start_utf8_byte": len(prefix.encode("utf-8")),
                        "line_start": not prefix.rsplit("\n", 1)[-1].strip()})
    return {"physical_page": page, "raw_sha256": sha256(payload).hexdigest(),
            "codepoints": len(text), "utf8_bytes": len(payload), "matches": matches}


def diagnose(pages):
    if list(pages) != [11, 12, 13]:
        raise ValueError("PAGE_SCOPE_MISMATCH")
    rows = [inspect_page(payload, page) for page, payload in pages.items()]
    hits = [row for row in rows for _ in row["matches"]]
    status = ("UNIQUE_EXPECTED_PAGE" if len(hits) == 1 and hits[0]["physical_page"] == 12
              else "NO_MATCH" if not hits else "WRONG_PAGE_OR_AMBIGUOUS")
    return {"schema": "scriptorium-pallada-opening-probe-v1", "volume": 6,
            "carrier_sha256": CARRIER_SHA256, "reference": REFERENCE,
            "reference_printed_page": 11, "reference_edition_year": 1952,
            "anchor_sha256": ANCHOR_SHA256, "anchor_tokens": ANCHOR_TOKENS,
            "comparison": "casefold, whitespace tokens, terminal Cyrillic hard sign omitted",
            "status": status, "pages": rows, "scan_anchor_verified": False,
            "body_selection": "NOT_RUN", "reference_accuracy": "NOT_RUN",
            "admitted_for_calibration": False, "m2_parity_admissible": False,
            "source_text_included": False}


# Manually read from the Commons thumbnails of physical pages 12 and 13,
# printed folios 1 and 2. Wikisource validated Page revisions corroborate the
# same readings. Hashes bind short windows only; thumbnail bytes are not pinned.
# (reference page, zero-based reference token start, width, literal, normalized)
SCAN_WINDOWS = (
    (12, 0, 4, "096034d9e35b763e284f6e0f4002e8cb9b203d33fed57c6fe69b70102b78f5f8",
     "b6afd54fec485da9a17290ea7842f9756ee1d6ae1a107e113390e3cc925705f6"),
    (12, 1, 4, "4193739c6caa5c0f1c5177e5b103299e63bf6dc4cc0461d9b7397b1e3cc15fb5",
     "0e065e03338acb8e9f6230cde99cb68e07bbb2e7fe583d94c629e628ecbe8848"),
    (12, 2, 4, "6ad4272290ecdef39655d2d6ecab868ace027903479a35cdf9c5fc53a6fff0e9",
     "da691a05b93496dadafa8847e68e0495a2508569ce048c83d07cb6ea51aec973"),
    (12, 3, 4, "4cdf7763e34459b8bc17d40e1fd709213779a5d57286770cfbe3de2a47d5191c",
     "4cdf7763e34459b8bc17d40e1fd709213779a5d57286770cfbe3de2a47d5191c"),
    (12, 4, 4, "6136d504e730186f32dafee513f5084228df0e5b41c31cb31d34b4e86a45b68a",
     "6136d504e730186f32dafee513f5084228df0e5b41c31cb31d34b4e86a45b68a"),
    (13, 0, 5, "294f832a94ad9f9bd235ed6860e4221a983dca46cfae15f65921e48949208867",
     "69feec539710661086e8cebd360faa6937a0a2b7596f0e20af7ce4a0c12fc31c"),
)


def inspect_window(pages, reference_page, start, width, literal, normalized):
    return {"reference_physical_page": reference_page, "reference_token_start": start,
            "width": width, "literal_sha256": literal, "normalized_sha256": normalized,
            "pages": [{"physical_page": page,
                       "literal_matches": inspect_page(payload, page, literal, width,
                                                       normalize=lambda token: token)["matches"],
                       "normalized_matches": inspect_page(payload, page, normalized, width)["matches"]}
                      for page, payload in pages.items()]}


def diagnose_scan(pages):
    # The original cross-edition result remains byte-compatible as a nested receipt.
    baseline = diagnose(pages)
    return {"schema": "scriptorium-pallada-scan-anchor-localization-v1",
            "baseline": baseline,
            "scan_observation_date": "2026-12-05",
            "scan_provider": "Commons thumbnail, carrier directory 4/4d, description oldid 1118487037",
            "scan_thumbnail_bytes_verified": False,
            "reference_pages": [
                {"physical_page": 12, "printed_folio": 1, "wikisource_oldid": 2314221,
                 "manual_reference_tokens": 8, "normalized_full_anchor_sha256": ANCHOR_SHA256,
                 "matches_1952_anchor_digest": True},
                {"physical_page": 13, "printed_folio": 2, "wikisource_oldid": 2314223,
                 "manual_reference_tokens": 5}],
            "literal_comparison": "whitespace tokens; preserve case, punctuation and historical glyphs",
            "normalized_comparison": baseline["comparison"],
            "windows": [inspect_window(pages, *window) for window in SCAN_WINDOWS],
            "body_selection": "NOT_RUN", "reference_accuracy": "NOT_RUN",
            "print_collation": "SHORT_REFERENCE_WINDOWS_ONLY",
            "admitted_for_calibration": False, "m2_parity_admissible": False,
            "source_text_included": False}


def main():
    import argparse
    import json
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .pallada_djvu_inventory import (CARRIERS, InventoryRefused, inspect_carrier,
                                         download, verify_carrier, run_tool, require_cli_package_version)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-version", required=True)
    parser.add_argument("--security-replay", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--scan-localization", action="store_true")
    modes.add_argument("--opening-divergence", action="store_true")
    args = parser.parse_args()
    try:
        require_cli_package_version(args.package_version, security_replay=args.security_replay)
        with TemporaryDirectory(prefix="pallada-opening-") as directory:
            path = Path(directory) / "carrier.djvu"
            carrier = CARRIERS[6]
            download(carrier, path)
            if verify_carrier(path, carrier)["sha256"] != CARRIER_SHA256:
                raise InventoryRefused("SHA256_MISMATCH")
            if run_tool(["djvused", str(path), "-e", "n"]).strip() != b"406":
                raise InventoryRefused("PAGE_COUNT_MISMATCH")
            if args.security_replay:
                inspect_carrier(path, carrier, package_version=args.package_version, security_replay=True)
            pages = {p: run_tool(["djvutxt", f"--page={p}", str(path)])
                     for p in (11, 12, 13)}
            if args.opening_divergence:
                from .pallada_opening_divergence import diagnose_divergence
                receipt = diagnose_divergence(pages, normalized_token, ANCHOR_SHA256)
                receipt["localization"] = diagnose_scan(pages)
            else:
                receipt = diagnose_scan(pages) if args.scan_localization else diagnose(pages)
        receipt["extractor_version"] = args.package_version
        if args.security_replay:
            receipt["security_inventory_verified"] = True
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2)
            handle.write("\n")
    except (OSError, ValueError):
        parser.exit(2, "Opening probe refused: input or extraction failure\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
