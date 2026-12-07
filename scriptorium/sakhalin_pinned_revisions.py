"""Replay the accepted Sakhalin metadata pins without requesting source text."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

from .sakhalin_revisions import capture
from .wikisource_freeze import _api_query

MANIFEST_SHA256 = "ed98a36cb4e8c6347a3ef3324750351691477ffd8b779ffda47a040bcf575a30"
DEFAULT_MANIFEST = Path("corpus/candidates/chekhov-sakhalin-source-revisions.json")


def load_pins(raw: bytes):
    if sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Sakhalin accepted inventory digest mismatch")
    manifest = json.loads(raw)
    rows = (manifest["index"], *manifest["chapters"])
    records = {row["title"]: {key: row[key] for key in
               ("page_id", "revision_id", "revision_timestamp", "mediawiki_sha1")}
               for row in rows}
    if capture(fetcher=lambda _: records) != manifest:
        raise ValueError("Sakhalin inventory contract mismatch")
    return rows


def replay(raw: bytes, *, query=_api_query):
    rows = load_pins(raw)
    expected = {row["revision_id"]: row for row in rows}
    payload = query({
        "action": "query", "prop": "info|revisions",
        "revids": "|".join(map(str, expected)),
        "rvprop": "ids|timestamp|sha1",
    })
    if not isinstance(payload, dict) or set(payload) - {"batchcomplete", "query"}:
        raise ValueError("unexpected pinned metadata response")
    result = payload.get("query")
    if not isinstance(result, dict) or set(result) != {"pages"}:
        raise ValueError("incomplete pinned metadata response")
    pages = result["pages"]
    if not isinstance(pages, list) or len(pages) != len(rows):
        raise ValueError("pinned metadata page count mismatch")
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
        if not isinstance(revision, dict) or set(revision) != {
            "revid", "parentid", "timestamp", "sha1"
        }:
            raise ValueError("unexpected pinned revision fields")
        rid = revision["revid"]
        if type(rid) is not int or rid not in expected or rid in seen:
            raise ValueError("unexpected or repeated revision id")
        row = expected[rid]
        if (type(page.get("pageid")) is not int
            or page["pageid"] != row["page_id"]
            or page.get("title") != row["title"]
            or revision["timestamp"] != row["revision_timestamp"]
            or revision["sha1"] != row["mediawiki_sha1"]):
            raise ValueError("pinned revision metadata drift")
        seen.add(rid)
    if seen != set(expected):
        raise ValueError("incomplete pinned revision inventory")
    return {
        "profile": "scriptorium-sakhalin-pinned-metadata-v1",
        "manifest_sha256": MANIFEST_SHA256,
        "verified_metadata_records": len(seen),
        "verified_chapters": len(seen) - 1,
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = replay(args.manifest.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
