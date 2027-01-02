"""Observe latest metadata for dependencies reported by current Dersu parses.

A later metadata lookup is not a record of the revisions actually expanded by
MediaWiki, nor of the historical renderer. Do not fetch or emit dependency text.
"""
from collections import Counter
from hashlib import sha256
import re

MAX_DEPENDENCIES = 200
BATCH_SIZE = 20


def dependency_keys(deps):
    keys = set()
    for dep in deps:
        ns, title = dep.get("ns"), dep.get("title")
        if (type(ns) is not int or ns < 0 or not isinstance(title, str)
                or not title or title != title.strip() or "|" in title
                or any(ord(c) < 32 for c in title)):
            raise ValueError("DEPENDENCY_KEY_REFUSED")
        key = (ns, title)
        if key in keys:
            raise ValueError("DUPLICATE_DEPENDENCY")
        keys.add(key)
    return keys


def observe_latest(keys, *, query):
    """Resolve exact reported titles, without redirect following or prose."""
    ordered = sorted(set(keys))
    if len(ordered) > MAX_DEPENDENCIES or len({t for _, t in ordered}) != len(ordered):
        raise ValueError("DEPENDENCY_INVENTORY_REFUSED")
    observations = {}
    seen_page_ids = set()
    seen_revision_ids = set()
    for offset in range(0, len(ordered), BATCH_SIZE):
        batch = set(ordered[offset:offset + BATCH_SIZE])
        response = query({"action": "query", "prop": "info|revisions",
                          "titles": "|".join(t for _, t in sorted(batch)),
                          "rvprop": "ids|timestamp|sha1"})
        if not isinstance(response, dict) or any(
            key in response for key in ("error", "errors", "warnings", "continue")
        ):
            raise ValueError("DEPENDENCY_RESPONSE_REFUSED")
        result = response.get("query", {})
        pages = result.get("pages")
        if (not isinstance(pages, list) or len(pages) != len(batch)
                or any(result.get(k) for k in ("normalized", "redirects", "converted"))):
            raise ValueError("DEPENDENCY_PAGE_INVENTORY_REFUSED")
        for page in pages:
            key = (page.get("ns"), page.get("title"))
            if (type(key[0]) is not int or key not in batch or key in observations
                    or "invalid" in page):
                raise ValueError("DEPENDENCY_PAGE_IDENTITY_REFUSED")
            row = {"namespace": key[0],
                   "title_sha256": sha256(key[1].encode("utf-8")).hexdigest()}
            if "missing" in page:
                if "revisions" in page or "lastrevid" in page:
                    raise ValueError("DEPENDENCY_MISSING_CONFLICT")
                row["status"] = "MISSING_AT_LOOKUP"
            else:
                pid, rid = page.get("pageid"), page.get("lastrevid")
                revisions = page.get("revisions")
                if (type(pid) is not int or pid <= 0 or pid in seen_page_ids
                        or type(rid) is not int or rid <= 0 or rid in seen_revision_ids
                        or not isinstance(revisions, list) or len(revisions) != 1):
                    raise ValueError("DEPENDENCY_REVISION_IDENTITY_REFUSED")
                rev = revisions[0]
                stamp, digest = rev.get("timestamp"), rev.get("sha1")
                if (type(rev.get("revid")) is not int or rev["revid"] != rid
                        or not isinstance(stamp, str)
                        or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp)
                        or not isinstance(digest, str)
                        or not re.fullmatch(r"[0-9a-f]{40}", digest)
                        or any(k in rev for k in ("sha1hidden", "texthidden", "suppressed"))):
                    raise ValueError("DEPENDENCY_REVISION_METADATA_REFUSED")
                seen_page_ids.add(pid)
                seen_revision_ids.add(rid)
                row.update(page_id=pid, revision_id=rid, revision_timestamp=stamp,
                           mediawiki_sha1=digest,
                           status=("REDIRECT_REVISION_OBSERVED_TARGET_UNRESOLVED"
                                   if "redirect" in page else "LATEST_REVISION_OBSERVED"))
            observations[key] = row
        if not batch <= observations.keys():
            raise ValueError("DEPENDENCY_INCOMPLETE")
    return observations


def dependency_report(chapters, *, query):
    """Join transient reported names to metadata; emit only identities/digests."""
    observations = observe_latest(
        {key for _, keys in chapters for key in keys}, query=query)
    records = []
    for identity, keys in chapters:
        rows = [observations[key] for key in sorted(keys)]
        records.append({**identity, "dependencies": rows})
    return {
        "profile": "scriptorium-dersu-reported-current-dependencies-v1",
        "scope": "LATEST_METADATA_LOOKUP_AFTER_CURRENT_PARSE_NOT_EFFECTIVE_EXPANSION",
        "unique_reported_dependencies": len(observations),
        "status_counts": dict(Counter(row["status"] for row in observations.values())),
        "chapter_count": len(records), "chapters": records,
        "effective_dependency_revisions": "NOT_VERIFIED",
        "historical_render_equivalence": "NOT_VERIFIED",
        "individual_note_identity": "NOT_RUN",
        "author_editor_attribution": "UNVERIFIED",
        "editorial_rights": "UNVERIFIED", "literary_body": "NOT_RUN",
        "size_threshold": "NOT_RUN", "first_edition_equivalence": "NOT_VERIFIED",
        "fantlab_input_identity": "UNKNOWN", "corpus_admitted": False,
    }
