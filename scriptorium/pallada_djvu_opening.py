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


def inspect_page(payload, page, anchor=ANCHOR_SHA256, width=ANCHOR_TOKENS):
    text = payload.decode("utf-8", errors="strict")
    tokens = list(re.finditer(r"\S+", text))
    matches = []
    for i in range(len(tokens) - width + 1):
        window = tokens[i:i + width]
        key = " ".join(normalized_token(m.group()) for m in window)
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


def main():
    import argparse
    import json
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from .pallada_djvu_inventory import (CARRIERS, PACKAGE_VERSION, InventoryRefused,
                                         download, verify_carrier, run_tool)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.package_version != PACKAGE_VERSION:
            raise InventoryRefused("TOOL_VERSION_MISMATCH")
        with TemporaryDirectory(prefix="pallada-opening-") as directory:
            path = Path(directory) / "carrier.djvu"
            carrier = CARRIERS[6]
            download(carrier, path)
            if verify_carrier(path, carrier)["sha256"] != CARRIER_SHA256:
                raise InventoryRefused("SHA256_MISMATCH")
            if run_tool(["djvused", str(path), "-e", "n"]).strip() != b"406":
                raise InventoryRefused("PAGE_COUNT_MISMATCH")
            receipt = diagnose({p: run_tool(["djvutxt", f"--page={p}", str(path)])
                                for p in (11, 12, 13)})
        receipt["extractor_version"] = args.package_version
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2)
            handle.write("\n")
    except (OSError, ValueError):
        parser.exit(2, "Opening probe refused: input or extraction failure\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
