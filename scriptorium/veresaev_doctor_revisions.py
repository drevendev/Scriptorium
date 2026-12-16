"""Capture source-free metadata for Veresaev's 22-chapter 1913 modernized Wikisource route."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from .running_waves_revisions import fetch_page_revisions

TITLE = "Записки врача (Вересаев)"
EDITION = TITLE + "/1913 (ВТ:Ё)"
SCAN_INDEX = "Индекс:ПСС В. В. Вересаева (1913) том 1.pdf"
OBSERVED_REVISIONS = {-2: 5760812, -1: 5761523, 0: 5760674, 1: 5760665, 22: 5760795}
VERSION = "scriptorium-veresaev-doctor-source-inventory-v1"


def expected_pages():
    return (
        {"ordinal": -2, "title": TITLE},
        {"ordinal": -1, "title": SCAN_INDEX},
        {"ordinal": 0, "title": EDITION},
    ) + tuple(
        {"ordinal": n, "title": f"{EDITION}/{n:02d}"} for n in range(1, 23)
    )


def capture(*, fetcher=fetch_page_revisions):
    pages = expected_pages()
    observed = fetcher(pages)
    if set(observed) != {p["title"] for p in pages}:
        raise ValueError("unexpected title inventory")
    rows = []
    page_ids, revision_ids = set(), set()
    for page in pages:
        record = observed[page["title"]]
        if set(record) != {"page_id", "revision_id", "revision_timestamp", "mediawiki_sha1"}:
            raise ValueError("unexpected metadata fields")
        pid, rid = record["page_id"], record["revision_id"]
        if type(pid) is not int or pid <= 0 or pid in page_ids:
            raise ValueError("invalid or duplicate page identity")
        if type(rid) is not int or rid <= 0 or rid in revision_ids:
            raise ValueError("invalid or duplicate revision identity")
        if page["ordinal"] in OBSERVED_REVISIONS and rid != OBSERVED_REVISIONS[page["ordinal"]]:
            raise ValueError("observed revision drift")
        timestamp, digest = record["revision_timestamp"], record["mediawiki_sha1"]
        if not isinstance(timestamp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp):
            raise ValueError("invalid revision timestamp")
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{40}", digest):
            raise ValueError("invalid revision digest")
        page_ids.add(pid)
        revision_ids.add(rid)
        rows.append({**page, **record})
    return {
        "manifest_version": VERSION,
        "candidate_id": "veresaev-doctor-1913-ru",
        "source_index": "https://ru.wikisource.org/wiki/Special:PermanentLink/5760812",
        "declared_edition": "Marx 1913, vol. I; modernized and yo-marked Wikisource rendering",
        "chapter_count": 22,
        "edition_list": rows[0],
        "scan_index": rows[1],
        "preface": rows[2],
        "chapters": rows[3:],
        "preface_inclusion": "UNDECIDED",
        "print_end_boundary": "UNVERIFIED_CONFLICT_343_345",
        "character_threshold": "NOT_RUN",
        "source_text_included": False,
        "scope": "METADATA_ONLY_PENDING_INDEPENDENT_ACCEPTANCE",
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = capture()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
