"""Offline, source-free candidate check; not a qualified literary-body extractor."""
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import argparse
import json
import unicodedata

RAW_SHA256 = "9d3129cf9fc41b53cb448a0d85a7e39487949628fe45fd18c51fe12dace8838c"
COLLAPSED_SHA256 = "86742582350b1312b29ef53573ad45a1602dc27628d6e1dda5cea975ee9bc949"
CHARACTERS = 667892
NONSPACE = 561292
START = "Часть первая. РАДУГА"
END = "30 июля 2014г – 22 января 2015г"
LICENSE = "Creative Commons Attribution–ShareAlike 4.0 International (CC BY-SA 4.0)."
CERTIFICATE = "225072301619"
MAX_BYTES = 8 * 1024 * 1024


class _Surface(HTMLParser):
    """Keep structural breaks distinct from collapsed comparison text."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "head"} and self.hidden is None:
            self.hidden = tag
        if self.hidden is None and tag in {"br", "div", "p", "li", "tr", "td", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        elif self.hidden is None and tag in {"div", "p", "li", "tr", "td", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.hidden is None:
            self.parts.append(data)


def _collapse(value):
    return " ".join(unicodedata.normalize("NFC", value).split())


def build_preflight(raw):
    """Refuse drift; emit no body, snippets, or arbitrary page metadata."""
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
    starts = [i for i, line in enumerate(lines) if _collapse(line) == START]
    ends = [i for i, line in enumerate(lines) if _collapse(line) == END]
    if len(starts) != 1 or len(ends) != 1 or starts[0] >= ends[0]:
        raise ValueError("BOUNDARY_NOT_UNIQUE_OR_ORDERED")
    tail = _collapse("\n".join(lines[ends[0] + 1:]))
    if LICENSE not in tail or CERTIFICATE not in tail:
        raise ValueError("LICENSE_OR_CERTIFICATE_MISSING")
    body = unicodedata.normalize("NFC", "\n".join(lines[starts[0]:ends[0]]).strip())
    collapsed = _collapse(body)
    if (len(collapsed) != CHARACTERS or sum(not c.isspace() for c in collapsed) != NONSPACE
            or sha256(collapsed.encode("utf-8")).hexdigest() != COLLAPSED_SHA256):
        raise ValueError("COLLAPSED_BODY_IDENTITY_MISMATCH")
    return {
        "profile": "gvelesiani-rainbow-offline-candidate-v1",
        "source_url": "https://proza.ru/2025/07/23/1619",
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
