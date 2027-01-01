"""Replay the accepted Dersu metadata receipt by immutable revision IDs (#917).

No literary text is requested or returned. This verifies revision metadata, not
historical rendering, body completeness, editorial rights or FantLab identity.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

from .dersu_modern_revisions import capture
from .wikisource_freeze import _api_query

RECEIPT_SHA256 = "16a217b7dda9cff564faa0ad1598a7081f05d9526260b35dd4a41ee009b27358"


def load_receipt(raw: bytes):
    if sha256(raw).hexdigest() != RECEIPT_SHA256:
        raise ValueError("reviewed receipt digest mismatch")
    receipt = json.loads(raw)
    rows = [receipt["index"], *receipt["chapters"]]
    records = {
        row["title"]: {key: row[key] for key in
                       ("page_id", "revision_id", "revision_timestamp", "mediawiki_sha1")}
        for row in rows
    }
    if capture(fetcher=lambda _: records) != receipt:
        raise ValueError("reviewed receipt schema mismatch")
    return rows


def replay(raw: bytes, *, query=_api_query):
    rows = load_receipt(raw)
    expected = {row["revision_id"]: row for row in rows}
    response = query({
        "action": "query",
        "prop": "revisions",
        "revids": "|".join(str(row["revision_id"]) for row in rows),
        "rvprop": "ids|timestamp|sha1",
    })
    if not isinstance(response, dict) or any(
        key in response for key in ("error", "warnings", "continue")
    ):
        raise ValueError("unexpected revision response")
    result = response.get("query")
    pages = result.get("pages") if isinstance(result, dict) else None
    if not isinstance(pages, list) or len(pages) != len(rows) or "badrevids" in result:
        raise ValueError("unexpected pinned page inventory")
    seen = set()
    for page in pages:
        if not isinstance(page, dict) or any(
            key in page for key in ("missing", "invalid", "redirect")
        ):
            raise ValueError("unexpected pinned page")
        revisions = page.get("revisions")
        if not isinstance(revisions, list) or len(revisions) != 1:
            raise ValueError("expected one pinned revision per page")
        revision = revisions[0]
        if not isinstance(revision, dict) or set(revision) - {
            "revid", "parentid", "timestamp", "sha1"
        }:
            raise ValueError("unexpected revision fields")
        rid = revision.get("revid")
        if type(rid) is not int or rid not in expected or rid in seen:
            raise ValueError("unknown or duplicate pinned revision")
        row = expected[rid]
        if (
            type(page.get("pageid")) is not int
            or page["pageid"] != row["page_id"]
            or page.get("title") != row["title"]
            or revision.get("timestamp") != row["revision_timestamp"]
            or revision.get("sha1") != row["mediawiki_sha1"]
        ):
            raise ValueError("pinned revision metadata mismatch")
        seen.add(rid)
    if seen != set(expected):
        raise ValueError("incomplete pinned revision inventory")
    return {
        "profile": "scriptorium-dersu-pinned-metadata-replay-v1",
        "receipt_sha256": RECEIPT_SHA256,
        "verified_metadata_records": len(seen),
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "first_edition_equivalence": "NOT_VERIFIED",
        "stable_render_equivalence": "NOT_VERIFIED",
        "size_threshold": "NOT_RUN",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(replay(args.manifest.read_bytes()), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
