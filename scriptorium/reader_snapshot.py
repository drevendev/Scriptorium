"""Opt-in expansion of the historical Reader snapshot from reviewed #780/#781 evidence."""
from decimal import Decimal
from hashlib import sha1, sha256
from importlib.resources import files
import json

LEGACY_BLOB = "a84986fd72ad616006b8ce179d1653e5ecf13729"
RECEIPT_SHA256 = "c1d0a9905d34ecd27714ae2aa3d2c439714e80f8d33ce278ded3070505d2eb69"
EVIDENCE_URL = ("https://github.com/drevendev/Scriptorium/blob/"
                "e84d7cc0896f7bc990a967c7b10ab2da83f94b94/assets/beketova-complete-diagnostic.json")


def git_blob(raw: bytes) -> str:
    return sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def expand_snapshot(legacy: bytes, receipt: bytes) -> bytes:
    """Change only Beketova's observations/provenance and aggregate counts.

    Both inputs are immutable, reviewed, source-free artifacts. No source text,
    unreviewed receipt or newly inferred observation is accepted.
    """
    if git_blob(legacy) != LEGACY_BLOB or sha256(receipt).hexdigest() != RECEIPT_SHA256:
        raise ValueError("expanded Reader input digest mismatch")
    snapshot = json.loads(legacy)
    complete = json.loads(receipt)
    book, = (b for b in snapshot["books"] if b["key"] == "beketova")
    if (book["candidate_id"] != complete["candidate_id"]
            or book["source_sha256"] != complete["body_identity"]["raw_sha256"]
            or book["profiles"] != complete["scriptorium"]["profiles"]
            or complete["source_revision"]["revision_id"] != 5304880):
        raise ValueError("Beketova evidence identity mismatch")
    rows = [{"id": r["metric_id"], "actual": r["value"], "reference": None,
             "status": r["measurement_status"].lower(),
             "kind": "extension" if r["compatibility_status"] == "extension" else "candidate"}
            for r in complete["metrics"]]
    by_id = {r["id"]: r for r in rows}
    if (len(rows) != 29 or len(by_id) != 29
            or sum(r["status"] == "measured" and r["actual"] is not None for r in rows) != 24
            or sum(r["status"] == "not_run" and r["actual"] is None for r in rows) != 5
            or any(by_id.get(r["id"]) != r for r in book["metrics"])):
        raise ValueError("Beketova metric coverage mismatch")
    book.update(metrics=rows, measured=24, unavailable=5,
                blob_sha1=git_blob(receipt), evidence_url=EVIDENCE_URL,
                source_revision_id=5304880)
    snapshot["produced_from"] += "; beketova-complete-merged-pr-781"
    snapshot["counts"].update(metrics_total=316, numeric_total=262, unavailable_total=54)
    result = (json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    # Verify that reserialization did not round retained decimal observations.
    old = json.loads(legacy, parse_float=Decimal)
    new = json.loads(result, parse_float=Decimal)
    exact = json.loads(receipt, parse_float=Decimal)
    if ([b for b in new["books"] if b["key"] != "beketova"]
            != [b for b in old["books"] if b["key"] != "beketova"]
            or [r["actual"] for b in new["books"] if b["key"] == "beketova" for r in b["metrics"]]
            != [r["value"] for r in exact["metrics"]]):
        raise ValueError("expanded Reader decimal drift")
    return result


def packaged_expanded_snapshot() -> bytes:
    data = files("scriptorium").joinpath("data")
    return expand_snapshot(data.joinpath("evidence-snapshot.json").read_bytes(),
                           data.joinpath("beketova-complete-diagnostic.json").read_bytes())
