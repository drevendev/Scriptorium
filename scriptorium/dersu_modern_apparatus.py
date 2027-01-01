"""Count raw apparatus markers on pinned Dersu chapter revisions.

This is a lexical inventory of markup, not a parser, rendered-text comparison,
attribution decision, or literary-body extraction. Never serialize source prose.
"""
from __future__ import annotations

import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import re

from .dersu_modern_pinned_replay import load_receipt, RECEIPT_SHA256
from .wikisource_replay import fetch_pinned_chapter_revisions

PROFILE = "scriptorium-dersu-raw-apparatus-inventory-v1"
HEADINGS = {
    "Примечания автора": "author_note_heading",
    "Примечания издательства": "publisher_note_heading",
    "Примечания издательства и редактора": "publisher_editor_note_heading",
    "Примечания": "generic_note_heading",
}
HEADING = re.compile(r"^[ \t]*(={2,6})[ \t]*([^=\r\n]+?)[ \t]*\1[ \t]*$", re.M)
REF = re.compile(r"<ref\b[^<>]*>", re.I)
GROUP = re.compile(r"\bgroup\s*=", re.I)


def describe(row, source):
    if not isinstance(source, str):
        raise ValueError("missing raw chapter")
    raw = source.encode("utf-8")
    if sha1(raw).hexdigest() != row["mediawiki_sha1"]:
        raise ValueError("raw content digest mismatch")
    counts = dict.fromkeys(HEADINGS.values(), 0)
    headings = HEADING.findall(source)
    for _, label in headings:
        key = HEADINGS.get(label.strip())
        if key is not None:
            counts[key] += 1
    refs = REF.findall(source)
    return {
        "ordinal": row["ordinal"],
        "revision_id": row["revision_id"],
        "raw_sha256": sha256(raw).hexdigest(),
        "raw_codepoints": len(source),
        "raw_utf8_bytes": len(raw),
        "literal_heading_count": len(headings),
        **counts,
        "ref_start_or_self_closing_tokens": len(refs),
        "ref_self_closing_tokens": sum(tag.rstrip().endswith("/>") for tag in refs),
        "ref_group_attribute_tokens": sum(bool(GROUP.search(tag)) for tag in refs),
        "ref_end_tokens": len(re.findall(r"</ref\s*>", source, re.I)),
        "references_start_tokens": len(re.findall(r"<references\b", source, re.I)),
        "template_open_delimiters": source.count("{{"),
        "noinclude_start_tokens": len(re.findall(r"<noinclude\b", source, re.I)),
        "comment_open_delimiters": source.count("<!--"),
    }


def audit(raw, *, fetcher=fetch_pinned_chapter_revisions):
    # The reviewed metadata receipt contains index plus 30 chapters. The index,
    # separate prefaces and appendices are not requested in this experiment.
    rows = load_receipt(raw)[1:]
    try:
        sources = fetcher(rows)
        if not isinstance(sources, dict) or set(sources) != {row["title"] for row in rows}:
            raise ValueError("unexpected chapter inventory")
        records = []
        for row in rows:
            try:
                records.append(describe(row, sources[row["title"]]))
            except (TypeError, ValueError, UnicodeError):
                raise ValueError(f"raw chapter identity refused at ordinal {row['ordinal']}") from None
    except (TypeError, ValueError, RuntimeError, OSError, KeyError) as exc:
        # Keep provider/title/content strings out of logs even on refusal.
        if isinstance(exc, ValueError) and re.fullmatch(
            r"raw chapter identity refused at ordinal (?:[1-9]|[12][0-9]|30)", str(exc)
        ):
            raise ValueError(str(exc)) from None
        raise ValueError("pinned chapter inventory refused") from None
    return {
        "profile": PROFILE,
        "receipt_sha256": RECEIPT_SHA256,
        "scope": "RAW_LITERAL_MARKERS_ONLY_INCLUDING_COMMENTS_AND_TEMPLATES",
        "verified_raw_chapters": len(records),
        "chapters": records,
        "author_editor_attribution": "UNVERIFIED",
        "synopsis_scope": "NOT_RUN",
        "rendered_scope": "NOT_RUN",
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "first_edition_equivalence": "NOT_VERIFIED",
        "size_threshold": "NOT_RUN",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = audit(args.manifest.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
