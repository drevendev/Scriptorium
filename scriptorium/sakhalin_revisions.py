"""Capture source-free metadata for Chekhov's 23-chapter Wikisource route."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from .running_waves_revisions import fetch_page_revisions

TITLE = "Остров Сахалин (Чехов)"
INDEX_REVISION = 5680798
OBSERVED_REVISIONS = {0: INDEX_REVISION, 21: 5808926, 22: 5800027, 23: 4932850}
VERSION = "scriptorium-sakhalin-source-inventory-v1"


def expected_pages():
    return ({"ordinal": 0, "title": TITLE},) + tuple(
        {"ordinal": n, "title": f"{TITLE}/Глава {n:02d}"} for n in range(1, 24)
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
        "candidate_id": "chekhov-sakhalin-ru",
        "source_index": "https://ru.wikisource.org/wiki/Special:PermanentLink/5680798",
        "declared_edition": "Nauka 1978, vol. 14/15, pp. 39–372",
        "chapter_count": 23,
        "index": rows[0],
        "chapters": rows[1:],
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
