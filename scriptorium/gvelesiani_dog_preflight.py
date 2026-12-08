"""Offline source-free preflight for the distinct Dog-Colored Road candidate."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import unicodedata

from .gvelesiani_rainbow_preflight import MAX_BYTES, LICENSE, _Surface, _collapse

RAW_SHA256 = "fe564e6f63397d39a28bb056d25dcd467d4ccc6c8ca9b027d3def73e8654edbd"
COLLAPSED_SHA256 = "a751329e6e694dab9888109029d5ec6fae9f22d1f36ee26e6664b1ce6b3ce595"
CHARACTERS = 436520
NONSPACE = 369948
START = "ПРОЛОГ"
EPILOGUE = "ЭПИЛОГ"
END = "Февраль 1997 – Январь 1998г"
CERTIFICATE = "216082701439"


def build_preflight(raw: bytes) -> dict:
    """Check only the supplied byte and collapsed-body pins; never emit prose."""
    if len(raw) > MAX_BYTES or sha256(raw).hexdigest() != RAW_SHA256:
        raise ValueError("RAW_IDENTITY_MISMATCH")
    parser = _Surface()
    try:
        parser.feed(raw.decode("cp1251"))
        parser.close()
    except (UnicodeError, ValueError):
        raise ValueError("HTML_DECODE_OR_PARSE_FAILED") from None
    if parser.hidden is not None:
        raise ValueError("UNCLOSED_HIDDEN_SECTION")
    lines = "".join(parser.parts).splitlines()
    anchors = [_collapse(line) for line in lines]
    markers = (START, EPILOGUE, END, LICENSE, "Свидетельство о публикации №" + CERTIFICATE)
    positions = [[i for i, line in enumerate(anchors) if line == marker] for marker in markers]
    if any(len(found) != 1 for found in positions):
        raise ValueError("BOUNDARY_OR_FOOTER_NOT_UNIQUE")
    start, epilogue, end, license_pos, certificate_pos = [found[0] for found in positions]
    if not start < epilogue < end < license_pos < certificate_pos:
        raise ValueError("BOUNDARY_OR_FOOTER_NOT_ORDERED")
    body = unicodedata.normalize("NFC", "\n".join(lines[start:end]).strip())
    collapsed = _collapse(body)
    if (len(collapsed) != CHARACTERS or sum(not c.isspace() for c in collapsed) != NONSPACE
            or sha256(collapsed.encode("utf-8")).hexdigest() != COLLAPSED_SHA256):
        raise ValueError("COLLAPSED_BODY_IDENTITY_MISMATCH")
    return {
        "profile": "gvelesiani-dog-offline-candidate-v1",
        "source_url": "https://proza.ru/2016/08/27/1439",
        "publication_certificate": CERTIFICATE,
        "raw_html_sha256": RAW_SHA256,
        "collapsed_candidate_sha256": COLLAPSED_SHA256,
        "collapsed_characters_including_spaces": len(collapsed),
        "collapsed_nonspace_characters": NONSPACE,
        "line_preserving_candidate_sha256": sha256(body.encode("utf-8")).hexdigest(),
        "line_preserving_candidate_line_breaks": body.count("\n"),
        "layout_equivalence": "NOT_VERIFIED",
        "third_party_material_rights": "UNRESOLVED",
        "author_only_scope": "NOT_VERIFIED",
        "corpus_admission": False,
        "m2_parity_admissible": False,
        "source_text_included": False,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html", type=Path, help="locally saved authorized exact HTML")
    args = cli.parse_args()
    try:
        with args.html.open("rb") as stream:
            receipt = build_preflight(stream.read(MAX_BYTES + 1))
    except OSError:
        cli.exit(2, "LOCAL_READ_FAILED\n")
    except ValueError as exc:
        cli.exit(2, str(exc) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
