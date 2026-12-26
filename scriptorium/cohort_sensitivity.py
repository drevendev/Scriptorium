"""Source-free, offline weighting diagnostic for eight selected Russian editions.

Membership is an explicit research selection, not an admitted genre taxonomy.
The snapshot and edition identities describe measurements, not authenticated rights.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import fmean

from .tag_profile import FEATURES, MIN_CHARS, _HASH, _PROFILE_ID, _read_json_object, _valid_profile_ids

VERSION = "scriptorium-eight-work-weighting-v1"
CORRECTED_VERSION = "scriptorium-seven-work-weighting-v2"
CURRENT_VERSION = "scriptorium-eight-work-weighting-v3"
MEMBERS = {
    "anna": ("leo-tolstoy", "Лев Толстой"),
    "resurrection": ("leo-tolstoy", "Лев Толстой"),
    "waves": ("alexander-grin", "Александр Грин"),
    "road": ("alexander-grin", "Александр Грин"),
    "karamazov": ("fyodor-dostoevsky", "Фёдор Достоевский"),
    "humiliated": ("fyodor-dostoevsky", "Фёдор Достоевский"),
    "oblomov": ("ivan-goncharov", "Иван Гончаров"),
    "hyperboloid": ("alexei-tolstoy", "Алексей Толстой"),
}


def _mean(values):
    return round(fmean(values), 6)


def _summarize(rows, metric):
    by_author = {}
    for row in rows:
        by_author.setdefault(row["author_group"], []).append(row["observations"][metric])
    # Do not round the intermediate author means.
    means = {key: fmean(vals) for key, vals in sorted(by_author.items())}
    work_values = [row["observations"][metric] for row in rows]
    author_folds = {key: _mean(v for k, v in means.items() if k != key) for key in means}
    work_folds = {row["key"]: _mean(v for i, v in enumerate(work_values) if i != j)
                  for j, row in enumerate(rows)}
    return {
        "id": metric, "unit": FEATURES[metric],
        "observed_works": len(rows), "observed_author_groups": len(means),
        "mean_per_work": _mean(work_values),
        "mean_per_author_group": _mean(means.values()),
        "leave_one_work_out_means": work_folds,
        "leave_one_author_group_out_means": author_folds,
        "leave_one_work_out_range": [min(work_folds.values()), max(work_folds.values())],
        "leave_one_author_group_out_range": [min(author_folds.values()), max(author_folds.values())],
    }


def build_receipt(snapshot, *, snapshot_sha256):
    """Historical v1 diagnostic; its Anna-containing averages are not same-profile evidence."""
    return _build_receipt(snapshot, snapshot_sha256=snapshot_sha256, members=MEMBERS,
                          schema="scriptorium-ru-reader-v2", version=VERSION)


def build_corrected_receipt(raw: bytes):
    """Fixed seven-work subset of the exact reviewed historical or expanded snapshot."""
    from .reader_profile_snapshot import correct_snapshot, SCHEMA
    from .reader_snapshot import git_blob
    corrected = correct_snapshot(raw)
    snapshot = json.loads(corrected)
    members = {key: value for key, value in MEMBERS.items() if key != "anna"}
    report = _build_receipt(snapshot, snapshot_sha256=sha256(corrected).hexdigest(),
                            members=members, schema=SCHEMA, version=CORRECTED_VERSION)
    anna, = (book for book in snapshot["books"] if book["key"] == "anna")
    if anna["profiles"] == report["source_metric_profiles"]:
        raise ValueError("expected historical profile split")
    report.update(source_snapshot_sha256=sha256(raw).hexdigest(),
                  source_snapshot_git_blob_sha1=git_blob(raw),
                  corrected_snapshot_git_blob_sha1=git_blob(corrected),
                  profile_correction_evidence_url=snapshot["profile_correction_evidence_url"],
                  excluded_works=[{"key": "anna", "reason": "incompatible historical measurement profile",
                                   "profiles": anna["profiles"]}])
    return report


def build_current_receipt(raw: bytes, receipt: bytes):
    """Restore Anna to the fixed cohort using only the reviewed current replay."""
    from .reader_current_snapshot import refresh_anna_snapshot, SCHEMA
    from .reader_snapshot import git_blob
    from .measured_pair import PROFILES

    refreshed = refresh_anna_snapshot(raw, receipt)
    snapshot = json.loads(refreshed)
    report = _build_receipt(snapshot, snapshot_sha256=sha256(refreshed).hexdigest(),
                            members=MEMBERS, schema=SCHEMA, version=CURRENT_VERSION)
    if report["source_metric_profiles"] != PROFILES:
        raise ValueError("unexpected current measurement profiles")
    report.update(source_snapshot_sha256=sha256(raw).hexdigest(),
                  source_snapshot_git_blob_sha1=git_blob(raw),
                  current_snapshot_git_blob_sha1=git_blob(refreshed),
                  profile_correction_evidence_url=snapshot["profile_correction_evidence_url"],
                  anna_current_receipt_git_blob_sha1=snapshot["anna_current_receipt_git_blob_sha1"],
                  anna_current_receipt_url=snapshot["anna_current_receipt_url"],
                  excluded_works=[])
    return report


def _build_receipt(snapshot, *, snapshot_sha256, members, schema, version):
    """Measure weighting sensitivity; incomplete observations fail closed, not imputed."""
    if (type(snapshot_sha256) is not str or not _HASH.fullmatch(snapshot_sha256)
            or type(snapshot) is not dict
            or snapshot.get("schema") != schema
            or snapshot.get("scientific_claim") != "DIAGNOSTIC_ONLY"
            or snapshot.get("fantlab_input_identity") != "UNKNOWN"
            or type(snapshot.get("counts")) is not dict
            or type(snapshot["counts"].get("m2_source_matched")) is not int
            or snapshot["counts"]["m2_source_matched"] != 0
            or type(snapshot.get("comparability")) is not dict
            or snapshot["comparability"].get("m2_parity_admissible") is not False):
        raise ValueError("unverified diagnostic boundary")
    books = snapshot.get("books")
    if type(books) is not list:
        raise ValueError("missing edition inventory")
    selected = {}
    for book in books:
        if type(book) is not dict or type(book.get("key")) is not str:
            raise ValueError("malformed edition")
        key = book["key"]
        if key in members:
            if key in selected:
                raise ValueError("duplicate selected key")
            selected[key] = book
    if set(selected) != set(members):
        raise ValueError("incomplete selected cohort")

    rows = []
    profiles = None
    seen = {field: set() for field in ("candidate_id", "family_id", "source_sha256")}
    for key, book in sorted(selected.items()):
        group, display_author = members[key]
        if (book.get("display_author") != display_author
                or book.get("language") != "ru" or book.get("original_language") != "ru"
                or "translator" not in book or book["translator"] is not None
                or book.get("text_status") != "measured"):
            raise ValueError("selected original/author metadata mismatch")
        for field in ("candidate_id", "family_id", "edition_id", "source_sha256"):
            value = book.get(field)
            pattern = _HASH if field == "source_sha256" else _PROFILE_ID
            if type(value) is not str or not pattern.fullmatch(value):
                raise ValueError("invalid selected edition identity")
            if field in seen:
                if value in seen[field]:
                    raise ValueError("duplicate selected work/body")
                seen[field].add(value)
        current = book.get("profiles")
        if not _valid_profile_ids(current) or (profiles is not None and current != profiles):
            raise ValueError("incompatible measurement profiles")
        profiles = current
        metrics = {}
        if type(book.get("metrics")) is not list:
            raise ValueError("missing metric inventory")
        for row in book["metrics"]:
            if type(row) is not dict or type(row.get("id")) is not str or row["id"] in metrics:
                raise ValueError("malformed metric inventory")
            metrics[row["id"]] = row
        values = {}
        for metric in ("fantlab.general.characters", *FEATURES):
            row = metrics.get(metric, {})
            value = row.get("actual")
            if (row.get("kind") != "candidate" or row.get("status") != "measured"
                    or type(value) not in (int, float) or not isfinite(value) or value < 0
                    or (FEATURES.get(metric) == "%" and value > 100)):
                raise ValueError("selected observation unavailable or malformed")
            values[metric] = value
        chars = values.pop("fantlab.general.characters")
        if type(chars) is not int or chars < MIN_CHARS:
            raise ValueError("selected edition below full-length threshold")
        rows.append({"key": key, "author_group": group,
                     **{field: book[field] for field in
                        ("candidate_id", "family_id", "edition_id", "source_sha256")},
                     "characters_including_spaces": chars, "observations": values})
    return {
        "schema_version": version, "snapshot_sha256": snapshot_sha256,
        "source_metric_profiles": profiles, "works": rows,
        "metrics": [_summarize(rows, metric) for metric in FEATURES],
        "scientific_boundary": {
            "class": "selected_cohort_weighting_diagnostic",
            "author_grouping": "explicit selection checked against snapshot display metadata",
            "tag_admission": False, "rights_independently_verified": False,
            "public_release_ready": False, "fantlab_parity": False,
            "m2_source_matched": 0, "source_text_included": False,
            "folds_are_confidence_intervals": False,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, help="explicit source-free snapshot; defaults to the verified installed snapshot")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--current-anna-receipt", type=Path,
                      help="current eight-work v3 using exact reviewed Anna JSON (#817)")
    mode.add_argument("--bundled-current", action="store_true",
                      help="current eight-work v3 using the installed exact #817 receipt; no download")
    mode.add_argument("--corrected-profiles", action="store_true",
                        help="use the pinned same-profile seven-work subset; exclude historical Anna explicitly")
    parser.add_argument("--format", choices=("json", "html"), default="json")
    parser.add_argument("--output", type=Path, help="exclusive-create local report destination")
    args = parser.parse_args(argv)
    try:
        if args.snapshot is None:
            from .measured_pair import _books, packaged_snapshot
            raw = packaged_snapshot()
            _books(raw)  # Reuse the installed snapshot's exact Git blob and profile checks.
            snapshot = json.loads(raw)
        else:
            raw, snapshot = _read_json_object(args.snapshot, "source-free snapshot")
        if args.current_anna_receipt is not None or args.bundled_current:
            from .reader_current_snapshot import packaged_anna_receipt, read_anna_receipt
            evidence = (packaged_anna_receipt() if args.bundled_current else
                        read_anna_receipt(args.current_anna_receipt))
            receipt = build_current_receipt(raw, evidence)
        elif args.corrected_profiles:
            receipt = build_corrected_receipt(raw)
        else:
            receipt = build_receipt(snapshot, snapshot_sha256=sha256(raw).hexdigest())
        if args.format == "html":
            from .cohort_sensitivity_html import render_built_receipt
            rendered = render_built_receipt(receipt)
        else:
            rendered = json.dumps(receipt, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if args.output is None:
            print(rendered, end="")
        else:
            with args.output.open("x", encoding="utf-8") as output:
                output.write(rendered)
    except (OSError, UnicodeError, ValueError, TypeError, OverflowError, RecursionError):
        parser.error("invalid selected-cohort evidence or destination; no source text processed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
