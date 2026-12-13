"""Versioned, opt-in provenance correction for pinned Reader JSON snapshots."""
from decimal import Decimal
import json

from .reader_snapshot import git_blob, LEGACY_BLOB
from .reader_profile_correction import ANNA_SOURCE, ANNA_EVIDENCE

EXPANDED_BLOB = "4ff1e99393af186764cf8927c64e2a9ecbb04196"
SCHEMA = "scriptorium-ru-reader-v3"


def correct_snapshot(raw: bytes) -> bytes:
    """Preserve all original numeric lexemes; change only pinned provenance."""
    digest = git_blob(raw)
    if digest not in (LEGACY_BLOB, EXPANDED_BLOB):
        raise ValueError("unrecognized historical Reader snapshot")
    old = json.loads(raw, parse_float=Decimal)
    if old["schema"] != "scriptorium-ru-reader-v2":
        raise ValueError("unexpected historical snapshot schema")
    anna, = (book for book in old["books"] if book["key"] == "anna")
    if (anna["candidate_id"] != "tolstoy-anna-karenina-ru"
            or anna["source_sha256"] != ANNA_SOURCE or len(anna["metrics"]) != 28
            or anna["profiles"]["metrics"] != "scriptorium-metrics-v4"
            or anna["profiles"]["punctuation"] != "scriptorium-punctuation-v2"):
        raise ValueError("historical Anna identity mismatch")

    # The two pinned, pretty-printed snapshots have identical Anna block layout.
    # Bound replacements to that block; never round-trip observations via floats.
    start = raw.index(b'"key": "anna"')
    end = raw.index(b'"key": "waves"', start)
    block = raw[start:end]
    for previous, replacement in (
        (b'"metrics": "scriptorium-metrics-v4"', b'"metrics": "scriptorium-metrics-v3"'),
        (b'"punctuation": "scriptorium-punctuation-v2"', b'"punctuation": "scriptorium-punctuation-v1"'),
    ):
        if block.count(previous) != 1:
            raise ValueError("unexpected historical profile layout")
        block = block.replace(previous, replacement)
    corrected = raw[:start] + block + raw[end:]
    marker = b'"schema": "scriptorium-ru-reader-v2",'
    if corrected.count(marker) != 1:
        raise ValueError("unexpected snapshot schema layout")
    provenance = {
        "source_snapshot_git_blob_sha1": digest,
        "profile_correction_evidence_url": ANNA_EVIDENCE,
    }
    replacement = ('"schema": "' + SCHEMA + '",' +
                   "".join("\n  " + json.dumps(k) + ": " + json.dumps(v) + ","
                           for k, v in provenance.items())).encode("utf-8")
    corrected = corrected.replace(marker, replacement)
    old.update(schema=SCHEMA, **provenance)
    anna["profiles"].update(metrics="scriptorium-metrics-v3",
                            punctuation="scriptorium-punctuation-v1")
    if json.loads(corrected, parse_float=Decimal) != old:
        raise ValueError("snapshot correction changed other data")
    return corrected
