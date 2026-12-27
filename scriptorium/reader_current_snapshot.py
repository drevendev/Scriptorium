"""Opt-in current-profile Anna projection; preserve both historical snapshots."""
from decimal import Decimal
import argparse
import json
from pathlib import Path

from .reader_snapshot import git_blob
from .reader_profile_snapshot import correct_snapshot
from .reader_profile_correction import ANNA_SOURCE, ANNA_EVIDENCE

SCHEMA = "scriptorium-ru-reader-v4"
# The accepted receipt is immutable; its exact length is independently pinned.
RECEIPT_BYTES = 7413
RECEIPT_BLOB = "7a6c6fd90f90be42465638017ab4872a54029463"
RECEIPT_PATH = "benchmarks/fantlab/work270306-current-profile-diagnostic.json"
RECEIPT_URL = ("https://github.com/drevendev/Scriptorium/blob/"
               "4125133e17882d7fed02d02c88cf51a2813ed92e/" + RECEIPT_PATH)
DASH = "fantlab.punctuation.dash.per_1000_words"


def read_anna_receipt(path: Path) -> bytes:
    """Read only the exact, bounded regular file accepted by the current Reader."""
    from .analyze import _read_bounded_regular_file

    raw = _read_bounded_regular_file(path, RECEIPT_BYTES, "current Anna receipt")
    if len(raw) != RECEIPT_BYTES or git_blob(raw) != RECEIPT_BLOB:
        raise ValueError("current Anna receipt identity mismatch")
    return raw


def packaged_anna_receipt() -> bytes:
    """Load the same immutable aggregate evidence from the installed wheel."""
    from importlib.resources import files

    raw = files("scriptorium").joinpath("data", "anna-current-profile-diagnostic.json").read_bytes()
    if len(raw) != RECEIPT_BYTES or git_blob(raw) != RECEIPT_BLOB:
        raise ValueError("bundled current Anna receipt identity mismatch")
    return raw


def _replace_once(raw: bytes, old: bytes, new: bytes) -> bytes:
    if raw.count(old) != 1:
        raise ValueError("unexpected pinned snapshot layout")
    return raw.replace(old, new, 1)


def refresh_anna_snapshot(raw: bytes, receipt: bytes) -> bytes:
    """Bind the accepted full-work replay; never accept arbitrary metric inputs."""
    correct_snapshot(raw)  # Enforce both historical snapshot pins and identity.
    if git_blob(receipt) != RECEIPT_BLOB:
        raise ValueError("current Anna receipt digest mismatch")
    old = json.loads(raw, parse_float=Decimal)
    evidence = json.loads(receipt, parse_float=Decimal)
    anna, = (b for b in old["books"] if b["key"] == "anna")
    rows = {r["id"]: r for r in anna["metrics"]}
    current = evidence["metrics"]
    if (evidence["candidate_id"] != anna["candidate_id"]
            or evidence["source_text"]["raw_sha256"] != ANNA_SOURCE
            or evidence["source_text"]["normalized_sha256"] != ANNA_SOURCE
            or evidence["source_text"]["edition_match"] != "unknown"
            or evidence["diagnostic_boundary"]["m2_parity_admissible"] is not False
            or evidence["evidence"]["historical_receipt_git_blob"] != anna["blob_sha1"]
            or evidence["profiles"] != {k: anna["profiles"][k] for k in
                                        ("metrics", "punctuation", "normalization")}
            or len(rows) != 28 or set(rows) != set(current)
            or sum(r["actual"] is not None for r in current.values()) != 23
            or any(rows[k]["reference"] != r["expected"]
                   or (rows[k]["actual"] is None) != (r["actual"] is None)
                   for k, r in current.items())
            or {k for k, r in current.items() if rows[k]["actual"] != r["actual"]} != {DASH}):
        raise ValueError("current Anna evidence mismatch")
    # Replace only the declared fields; preserve exact decimal lexemes everywhere.
    start = raw.index(b'"key": "anna"')
    end = raw.index(b'"key": "waves"', start)
    block = raw[start:end]
    previous = rows[DASH]["actual"]
    updated = current[DASH]["actual"]
    block = _replace_once(block, b'"actual": ' + str(previous).encode(),
                          b'"actual": ' + str(updated).encode())
    for key, value in (("blob_sha1", RECEIPT_BLOB), ("evidence_url", RECEIPT_URL)):
        prior = json.dumps(anna[key], ensure_ascii=False).encode()
        block = _replace_once(block, prior, json.dumps(value).encode())
        anna[key] = value
    rows[DASH]["actual"] = updated
    refreshed = raw[:start] + block + raw[end:]
    provenance = {
        "source_snapshot_git_blob_sha1": git_blob(raw),
        "profile_correction_evidence_url": ANNA_EVIDENCE,
        "anna_current_receipt_git_blob_sha1": RECEIPT_BLOB,
        "anna_current_receipt_url": RECEIPT_URL,
    }
    marker = b'"schema": "scriptorium-ru-reader-v2",'
    replacement = ('"schema": "' + SCHEMA + '",' +
                   "".join("\n  " + json.dumps(k) + ": " + json.dumps(v) + ","
                           for k, v in provenance.items())).encode()
    refreshed = _replace_once(refreshed, marker, replacement)
    previous_production = old["produced_from"]
    old["produced_from"] += "; anna-current-profile-merged-pr-817"
    refreshed = _replace_once(refreshed, json.dumps(previous_production).encode(),
                              json.dumps(old["produced_from"]).encode())
    old.update(schema=SCHEMA, **provenance)
    if json.loads(refreshed, parse_float=Decimal) != old:
        raise ValueError("current snapshot changed unrelated data")
    return refreshed


def main(argv=None) -> int:
    from .measured_pair import packaged_snapshot, packaged_expanded_snapshot
    from .analyze import _read_bounded_regular_file

    parser = argparse.ArgumentParser(description=__doc__)
    receipt = parser.add_mutually_exclusive_group(required=True)
    receipt.add_argument("--receipt", type=Path,
                         help="exact reviewed current-profile Anna JSON from #817")
    receipt.add_argument("--bundled-current", action="store_true",
                         help="use the exact reviewed receipt included in the installed Reader")
    parser.add_argument("--expanded-beketova", action="store_true")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="create a new JSON file; never overwrite")
    mode.add_argument("--check", type=Path, help="verify an existing JSON byte-for-byte; never modify")
    args = parser.parse_args(argv)
    try:
        raw = packaged_expanded_snapshot() if args.expanded_beketova else packaged_snapshot()
        evidence = packaged_anna_receipt() if args.bundled_current else read_anna_receipt(args.receipt)
        result = refresh_anna_snapshot(raw, evidence)
        if args.check is not None:
            if _read_bounded_regular_file(args.check, len(result), "saved snapshot") != result:
                parser.error("JSON differs from the exact current snapshot replay")
        else:
            with args.output.open("xb") as destination:
                destination.write(result)
    except FileExistsError:
        parser.error("output already exists; choose another destination")
    except (OSError, ValueError, TypeError, KeyError):
        parser.error("snapshot or current Anna receipt identity invalid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
