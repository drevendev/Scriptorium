"""Localize the journey/retrospective boundary in the pinned 1912 hidden layer.

Cross-edition electronic anchors are diagnostics, not diplomatic references or cuts.
"""
from hashlib import sha256
import re
from .pallada_djvu_opening import inspect_page, normalized_token

CARRIER_SHA256 = "75b25fb74f3bdeddc35707d9eef97bd1e33b7a0b699d85b0f8581d16ef7bc4a2"
PAGES = (10, 11, 12, 13, 533, 534, 535, 536, 572, 573, 574, 575, 576)
INDEX = "https://ru.wikisource.org/wiki/Special:PermanentLink/5571332"
REFERENCE = ("https://xn--80afwg8ah.xn--p1ai/otech_html/ivan-goncharov/"
             "goncharov-proizved/goncharov-fregat-pallada")
# Public-domain author's short boundary anchors from the electronic witness,
# print edition unspecified. The title alone comes from the 1912 index.
# (id, expected physical page, width, literal hash, diagnostic normalized hash, URL)
ANCHORS = (
    ("journey_end", 534, 11,
     "0a7f37dbedec1e1f1fd81728bec021e998e8e955fa01c3a7b50bc596175841f7",
     "0c7cdb12f8bda8aee3160837608a5dcfe8f514a47e8b16988e1fa2d8b900b319", REFERENCE + "17.html"),
    ("retrospective_title", 535, 3,
     "0249a5433b80d76634d2b5d8a1501555f02a1852b70376511495732a65b0c191",
     "4d367bee2284ae3b4b28d02122b56d6240ad200d396b7bfb3d7b25ef82b1a9e7", INDEX),
    ("retrospective_start", 535, 10,
     "0bdfe805f8837aa994939282cd610ad9e81d7fe4fa5ff8450c59779639f665ef",
     "0bdfe805f8837aa994939282cd610ad9e81d7fe4fa5ff8450c59779639f665ef", REFERENCE + "18.html"),
    ("retrospective_end", 573, 9,
     "40437bd3cd574befbe3c763f4cf00acaa8e7780167a4f3b6d425a7ab41b9a59c",
     "40437bd3cd574befbe3c763f4cf00acaa8e7780167a4f3b6d425a7ab41b9a59c", REFERENCE + "18.html"),
)


def normalize(token):
    # Diagnostic only; keep punctuation, digits, internal hard signs and ё/е.
    return normalized_token(token).translate(str.maketrans("ѣі", "еи"))


def diagnose(pages, *, anchors=ANCHORS):
    if tuple(pages) != PAGES:
        raise ValueError("PAGE_SCOPE_MISMATCH")
    inventory = []
    for page, payload in pages.items():
        text = payload.decode("utf-8", errors="strict")
        inventory.append({"physical_page": page, "raw_sha256": sha256(payload).hexdigest(),
                          "codepoints": len(text), "utf8_bytes": len(payload)})
    rows = []
    selected = {}
    for key, expected, width, literal, normalized, reference in anchors:
        literal_hits, normalized_hits = [], []
        for page, payload in pages.items():
            for digest, policy, hits in ((literal, lambda t: t, literal_hits),
                                         (normalized, normalize, normalized_hits)):
                for match in inspect_page(payload, page, digest, width, normalize=policy)["matches"]:
                    hits.append({"physical_page": page, **match})
        expected_hits = [h for h in normalized_hits if h["physical_page"] == expected]
        # The title may recur in a contents list or running head. Preserve all hits;
        # never let a heading elsewhere establish the narrative boundary.
        unique = len(expected_hits) == 1 and (key == "retrospective_title" or len(normalized_hits) == 1)
        if unique:
            selected[key] = expected_hits[0]
        rows.append({"anchor_id": key, "expected_physical_page": expected, "width": width,
                     "literal_sha256": literal, "normalized_sha256": normalized,
                     "reference": reference, "literal_hits": literal_hits,
                     "normalized_hits": normalized_hits,
                     "status": "UNIQUE_EXPECTED_IN_SCOPE" if unique else
                               "NO_MATCH" if not normalized_hits else "WRONG_PAGE_OR_AMBIGUOUS"})
    title = selected.get("retrospective_title")
    opening = selected.get("retrospective_start")
    ordered = bool(title and opening and title["line_start"] and
                   title["physical_page"] == opening["physical_page"] and
                   title["end_codepoint_exclusive"] <= opening["start_codepoint"])
    complete = len(selected) == len(anchors) and ordered
    return {"schema": "scriptorium-pallada-retrospective-probe-v1", "volume": 7,
            "carrier_sha256": CARRIER_SHA256, "index_reference": INDEX,
            "reference_kind": "CROSS_EDITION_ELECTRONIC_ANCHORS_AND_INDEX_TITLE",
            "reference_print_edition": "UNKNOWN", "pages": inventory, "anchors": rows,
            "normalization": "casefold, terminal Cyrillic hard sign omitted, yat/decimal i mapped; whitespace tokens",
            "title_before_opening": ordered,
            "status": "LOCAL_ANCHORS_MATCH" if complete else "UNRESOLVED",
            "print_collation": "NOT_RUN", "body_selection": "NOT_RUN",
            "reference_accuracy": "NOT_RUN", "minimum_300k_from_body": "NOT_RUN",
            "edition_rights_qualification": "NOT_RUN", "admitted_for_calibration": False,
            "fantlab_source_edition_match": "unknown", "m2_parity_admissible": False,
            "source_text_included": False}



TITLE = "через двадцать лет"
TITLE_EDIT_LIMIT = 2
TITLE_OFFSET_LIMIT = 32


def edit_distance(left, right):
    """Unit-cost Unicode codepoint Levenshtein distance."""
    row = list(range(len(right) + 1))
    for i, char in enumerate(left, 1):
        next_row = [i]
        for j, other in enumerate(right, 1):
            next_row.append(min(row[j] + 1, next_row[-1] + 1,
                                row[j - 1] + (char != other)))
        row = next_row
    return row[-1]


def diagnose_title_distance(pages):
    """Near-title observations only; never select a body boundary or correct text."""
    if tuple(pages) != PAGES:
        raise ValueError("PAGE_SCOPE_MISMATCH")
    expected = next(row for row in ANCHORS if row[0] == "retrospective_title")
    if sha256(TITLE.encode("utf-8")).hexdigest() != expected[4]:
        raise ValueError("TITLE_REFERENCE_MISMATCH")
    rows = []
    for page, payload in pages.items():
        text = payload.decode("utf-8", errors="strict")
        tokens = list(re.finditer(r"\S+", text))
        forms = [normalize(match.group()) for match in tokens]
        counts = [0] * (TITLE_EDIT_LIMIT + 1)
        offsets = []
        for start in range(len(tokens)):
            # Three reference tokens, at most two inserted token boundaries.
            for stop in range(start + 1, min(len(tokens), start + 5) + 1):
                candidate = " ".join(forms[start:stop])
                if abs(len(candidate) - len(TITLE)) > TITLE_EDIT_LIMIT:
                    continue
                distance = edit_distance(TITLE, candidate)
                if distance > TITLE_EDIT_LIMIT:
                    continue
                counts[distance] += 1
                first, last = tokens[start].start(), tokens[stop - 1].end()
                if len(offsets) < TITLE_OFFSET_LIMIT:
                    offsets.append({"start_codepoint": first, "end_codepoint_exclusive": last,
                                    "distance": distance, "raw_tokens": stop - start,
                                    "same_nonspace": candidate.replace(" ", "") == TITLE.replace(" ", ""),
                                    "line_start": not text[:first].rsplit("\n", 1)[-1].strip()})
        rows.append({"physical_page": page, "raw_sha256": sha256(payload).hexdigest(),
                     "counts_by_distance": counts,
                     "minimum_distance_within_limit": next((i for i, n in enumerate(counts) if n), None),
                     "offsets": offsets, "offsets_truncated": sum(counts) > len(offsets)})
    return {"schema": "scriptorium-pallada-title-distance-v1", "reference": INDEX,
            "reference_kind": "INDEX_TITLE_NOT_SCAN_TRANSCRIPTION",
            "reference_sha256": expected[4], "expected_physical_page": expected[1],
            "edit_limit": TITLE_EDIT_LIMIT, "offset_limit_per_page": TITLE_OFFSET_LIMIT,
            "window_tokens_min": 1, "window_tokens_max": 5,
            "pages": rows, "body_selection": "NOT_RUN", "print_collation": "NOT_RUN",
            "reference_accuracy": "NOT_RUN", "source_text_included": False}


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
    parser.add_argument("--title-distance-output", type=Path)
    args = parser.parse_args()
    try:
        require_cli_package_version(args.package_version, security_replay=args.security_replay)
        with TemporaryDirectory(prefix="pallada-retrospective-") as directory:
            path = Path(directory) / "carrier.djvu"
            carrier = CARRIERS[7]
            download(carrier, path)
            if verify_carrier(path, carrier)["sha256"] != CARRIER_SHA256:
                raise InventoryRefused("SHA256_MISMATCH")
            if run_tool(["djvused", str(path), "-e", "n"]).strip() != b"576":
                raise InventoryRefused("PAGE_COUNT_MISMATCH")
            if args.security_replay:
                inspect_carrier(path, carrier, package_version=args.package_version, security_replay=True)
            pages = {p: run_tool(["djvutxt", f"--page={p}", str(path)]) for p in PAGES}
            receipt = diagnose(pages)
            title_receipt = diagnose_title_distance(pages) if args.title_distance_output else None
        receipt["extractor_version"] = args.package_version
        if args.security_replay:
            receipt["security_inventory_verified"] = True
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2)
            handle.write("\n")
        if title_receipt is not None:
            title_receipt["carrier_sha256"] = CARRIER_SHA256
            title_receipt["extractor_version"] = args.package_version
            if args.security_replay:
                title_receipt["security_inventory_verified"] = True
            with args.title_distance_output.open("x", encoding="utf-8") as handle:
                json.dump(title_receipt, handle, sort_keys=True, indent=2)
                handle.write("\n")
    except InventoryRefused as exc:
        parser.exit(2, f"Retrospective probe refused: {exc}\n")
    except (OSError, ValueError):
        parser.exit(2, "Retrospective probe refused: input or extraction failure\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
