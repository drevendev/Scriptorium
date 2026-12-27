"""Fail-closed, source-free tag aggregation over measured edition snapshots.

A curation assertion is not independent legal verification: generated profiles are
private research previews and are NEVER automatically eligible for publication.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from math import fsum, isfinite, sqrt
from pathlib import Path
import re
from urllib.parse import urlsplit

VERSION = "scriptorium-tag-profile-preview-v1"
CORRECTED_VERSION = "scriptorium-tag-profile-preview-v2"
CURRENT_VERSION = "scriptorium-tag-profile-preview-v3"
CURATION_SCHEMA = "scriptorium-tag-curation-v1"
MIN_CHARS = 300_000
FEATURES = {
    "fantlab.general.mean_word_length_chars": "characters/word",
    "fantlab.general.mean_sentence_length_chars": "characters/sentence",
    "fantlab.dialogue.share_percent": "%",
    "fantlab.punctuation.comma.per_1000_words": "per 1000 words",
    "fantlab.punctuation.dash.per_1000_words": "per 1000 words",
}
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_PROFILE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:+/-]{0,119}\Z")


def _valid_profile_ids(profiles):
    """A profile map contains bounded identifiers, never arbitrary text."""
    return (type(profiles) is dict and bool(profiles)
            and all(type(key) is str and type(value) is str
                    and _PROFILE_ID.fullmatch(key) and _PROFILE_ID.fullmatch(value)
                    for key, value in profiles.items()))


def _exact(value, fields, description):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError("malformed " + description)
    return value


def _safe_text(value):
    if type(value) is not str or not value.strip() or len(value) > 160 or any(ord(c) < 32 for c in value):
        raise ValueError("invalid label")
    return value


def _url(value):
    if type(value) is not str or len(value) > 2048 or any(ord(c) < 33 for c in value):
        raise ValueError("invalid evidence URL")
    p = urlsplit(value)
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        raise ValueError("evidence URL must be credential-free HTTPS")
    return value


def _edition(snapshot, claimed):
    _exact(claimed, ("key", "candidate_id", "edition_id", "source_sha256", "language",
                     "translator", "rights", "annotations"), "edition claim")
    for field in ("key", "candidate_id", "edition_id", "source_sha256", "language", "translator"):
        if field not in snapshot or claimed[field] != snapshot[field]:
            raise ValueError("edition/source/translator mismatch: " + field)
    # Equal null or malformed identifiers are not evidence of an edition.
    # In particular, a missing translator field is not an explicit original.
    for field in ("key", "candidate_id", "edition_id"):
        if type(claimed[field]) is not str or not claimed[field].strip():
            raise ValueError("invalid edition identity: " + field)
    translator = claimed["translator"]
    if translator is not None:
        _exact(translator, ("id", "name", "authority_trace"), "translator identity")
        if any(type(value) is not str or not value.strip() for value in translator.values()):
            raise ValueError("invalid translator identity")
    if type(claimed["source_sha256"]) is not str or not _HASH.fullmatch(claimed["source_sha256"]):
        raise ValueError("invalid source hash")
    if snapshot.get("text_status") != "measured" or snapshot.get("language") != "ru":
        raise ValueError("not a measured Russian edition")
    rights = _exact(claimed["rights"], ("basis", "evidence_url", "reviewed"), "rights assertion")
    if rights["basis"] not in ("public_domain", "open_license", "explicit_permission") or rights["reviewed"] is not True:
        raise ValueError("rights not curator-reviewed")
    _url(rights["evidence_url"])
    return _measurement_values(snapshot)


def _measurement_values(snapshot):
    """Read qualified numeric observations from a measured Russian edition."""
    if snapshot.get("text_status") != "measured" or snapshot.get("language") != "ru":
        raise ValueError("not a measured Russian edition")
    raw_metrics = snapshot.get("metrics")
    if type(raw_metrics) is not list:
        raise ValueError("missing measurement rows")
    metric_map = {}
    for row in raw_metrics:
        if type(row) is not dict or type(row.get("id")) is not str or row["id"] in metric_map:
            raise ValueError("duplicate or malformed metrics")
        metric_map[row["id"]] = row
    char_row = metric_map.get("fantlab.general.characters")
    if (not isinstance(char_row, dict) or char_row.get("status") != "measured"
            or char_row.get("kind") != "candidate" or type(char_row.get("actual")) is not int
            or char_row["actual"] < MIN_CHARS):
        raise ValueError("unverified full-length text")
    profiles = snapshot.get("profiles")
    if not _valid_profile_ids(profiles):
        raise ValueError("invalid measurement profiles")
    observations = {}
    for metric, unit in FEATURES.items():
        row = metric_map.get(metric)
        if row is None:
            observations[metric] = None
            continue
        if row.get("kind") != "candidate" or "actual" not in row:
            raise ValueError("invalid observed metric state")
        if row.get("status") == "unavailable" and row["actual"] is None:
            observations[metric] = None
            continue
        if row.get("status") != "measured":
            raise ValueError("invalid observed metric status")
        val = row.get("actual")
        if type(val) not in (int, float) or not isfinite(val) or val < 0 or (unit == "%" and val > 100):
            raise ValueError("invalid observed metric")
        observations[metric] = float(val)
    return observations, profiles


def _summarize_metric(metric, unit, observations, count):
    """Canonical six-decimal statistics; keep exact extrema and missingness."""
    observed = [value for value in observations if value is not None]
    average = fsum(observed) / len(observed) if observed else None
    return {"id": metric, "unit": unit, "observed_count": len(observed),
            "missing_count": count - len(observed),
            "mean_per_work": round(average, 6) if average is not None else None,
            "population_stddev_between_works": (round(sqrt(fsum((v-average)**2 for v in observed) / len(observed)), 6)
                                                if len(observed) >= 2 else None),
            "minimum": min(observed) if observed else None,
            "maximum": max(observed) if observed else None}


def build_tag_profiles(snapshot: dict, curation: dict, *, snapshot_sha256: str) -> dict:
    """Historical v1 builder; retained for reproducibility, not corrected provenance."""
    return _build_tag_profiles(snapshot, curation, snapshot_sha256=snapshot_sha256)


def build_corrected_tag_profiles(raw: bytes, curation: dict) -> dict:
    """Bind exact reviewed historical bytes before applying the profile correction."""
    from .reader_profile_snapshot import correct_snapshot
    from .reader_snapshot import git_blob

    corrected_raw = correct_snapshot(raw)
    snapshot = json.loads(corrected_raw, object_pairs_hook=_unique_keys,
                          parse_constant=_reject_constant)
    result = _build_tag_profiles(snapshot, curation,
                                 snapshot_sha256=sha256(corrected_raw).hexdigest(),
                                 corrected_profiles=True)
    result.update(source_snapshot_git_blob_sha1=git_blob(raw),
                  corrected_snapshot_git_blob_sha1=git_blob(corrected_raw),
                  profile_correction_evidence_url=snapshot["profile_correction_evidence_url"])
    return result


def build_current_tag_profiles(raw: bytes, curation: dict, receipt: bytes) -> dict:
    """Aggregate the accepted Anna replay, with private curation gates intact."""
    from .reader_current_snapshot import refresh_anna_snapshot
    from .reader_snapshot import git_blob

    current_raw = refresh_anna_snapshot(raw, receipt)
    snapshot = json.loads(current_raw, object_pairs_hook=_unique_keys,
                          parse_constant=_reject_constant)
    result = _build_tag_profiles(snapshot, curation,
                                 snapshot_sha256=sha256(current_raw).hexdigest(),
                                 current_profiles=True)
    result.update(source_snapshot_git_blob_sha1=git_blob(raw),
                  current_snapshot_git_blob_sha1=git_blob(current_raw),
                  profile_correction_evidence_url=snapshot["profile_correction_evidence_url"],
                  anna_current_receipt_git_blob_sha1=snapshot["anna_current_receipt_git_blob_sha1"],
                  anna_current_receipt_url=snapshot["anna_current_receipt_url"])
    return result


def _build_tag_profiles(snapshot: dict, curation: dict, *, snapshot_sha256: str,
                        corrected_profiles: bool = False, current_profiles: bool = False) -> dict:
    """Aggregate only a single compatible complete analysis-profile map."""
    expected_schema = ("scriptorium-ru-reader-v4" if current_profiles else
                       "scriptorium-ru-reader-v3" if corrected_profiles else "scriptorium-ru-reader-v2")
    if type(snapshot_sha256) is not str or not _HASH.fullmatch(snapshot_sha256):
        raise ValueError("unbound source snapshot")
    if (type(snapshot) is not dict or snapshot.get("schema") != expected_schema
            or snapshot.get("scientific_claim") != "DIAGNOSTIC_ONLY"
            or snapshot.get("fantlab_input_identity") != "UNKNOWN"
            or type(snapshot.get("counts")) is not dict
            or snapshot["counts"].get("m2_source_matched") != 0
            or type(snapshot.get("comparability")) is not dict
            or snapshot["comparability"].get("m2_parity_admissible") is not False):
        raise ValueError("unverified scientific boundary")
    _exact(curation, ("schema", "taxonomy_version", "tags", "editions"), "curation catalog")
    if curation["schema"] != CURATION_SCHEMA or not isinstance(curation["taxonomy_version"], str) or not _ID.fullmatch(curation["taxonomy_version"]):
        raise ValueError("unsupported curation schema/taxonomy")
    tags = curation["tags"]
    if type(tags) is not list or not tags:
        raise ValueError("missing curated taxonomy")
    taxonomy = {}
    for tag in tags:
        _exact(tag, ("id", "label"), "tag")
        tag_id = tag["id"]
        if type(tag_id) is not str or not _ID.fullmatch(tag_id) or tag_id in taxonomy:
            raise ValueError("invalid or duplicate tag")
        taxonomy[tag_id] = _safe_text(tag["label"])
    books = snapshot.get("books")
    if type(books) is not list:
        raise ValueError("missing source editions")
    indexed = {}
    for book in books:
        if type(book) is not dict or type(book.get("key")) is not str or book["key"] in indexed:
            raise ValueError("duplicate source edition key")
        indexed[book["key"]] = book
    claims = curation["editions"]
    if type(claims) is not list:
        raise ValueError("invalid edition claims")
    matched = {key: [] for key in taxonomy}
    seen_keys, seen_sources, seen_candidates = set(), set(), set()
    baseline_profiles = None
    for claim in claims:
        if type(claim) is not dict or type(claim.get("key")) is not str or claim["key"] not in indexed:
            raise ValueError("unknown edition in curation")
        key = claim["key"]
        if key in seen_keys:
            raise ValueError("duplicate edition claim")
        seen_keys.add(key)
        book = indexed[key]
        measurements, profiles = _edition(book, claim)
        if baseline_profiles is None:
            baseline_profiles = profiles
        elif baseline_profiles != profiles:
            raise ValueError("incompatible analysis profiles")
        if book.get("source_sha256") in seen_sources or book.get("candidate_id") in seen_candidates:
            raise ValueError("duplicate work body or work identity")
        seen_sources.add(book["source_sha256"])
        seen_candidates.add(book["candidate_id"])
        annotations = claim["annotations"]
        if type(annotations) is not list:
            raise ValueError("invalid tag annotations")
        seen_tags = set()
        for annotation in annotations:
            _exact(annotation, ("tag_id", "authority", "certainty", "evidence_url"), "annotation")
            tag_id = annotation["tag_id"]
            if type(tag_id) is not str or tag_id not in taxonomy or tag_id in seen_tags:
                raise ValueError("unknown or duplicate tag annotation")
            seen_tags.add(tag_id)
            if annotation["authority"] not in ("human_curator", "documented_source") or annotation["certainty"] not in ("confirmed", "uncertain", "inferred"):
                raise ValueError("invalid tag evidence status")
            _url(annotation["evidence_url"])
            if annotation["certainty"] != "confirmed":
                continue
            matched[tag_id].append({"key": key, "candidate_id": book["candidate_id"],
                                    "edition_id": book["edition_id"], "source_sha256": book["source_sha256"],
                                    "rights_basis": claim["rights"]["basis"],
                                    "rights_evidence_url": claim["rights"]["evidence_url"],
                                    "tag_authority": annotation["authority"],
                                    "tag_evidence_url": annotation["evidence_url"],
                                    "measurements": measurements})
    output = []
    for tag_id, label in sorted(taxonomy.items()):
        group = sorted(matched[tag_id], key=lambda row: row["key"])
        values = []
        for metric, unit in FEATURES.items():
            values.append(_summarize_metric(metric, unit,
                                            [row["measurements"][metric] for row in group],
                                            len(group)))
        output.append({"tag_id": tag_id, "label": label, "confirmed_work_count": len(group),
                       "sample_warning": "NO_CONFIRMED_WORKS" if not group else ("SINGLE_WORK" if len(group) == 1 else "DESCRIPTIVE_ONLY"),
                       "works": [{k: v for k, v in row.items() if k != "measurements"} for row in group],
                       "metrics": values})
    return {"schema_version": (CURRENT_VERSION if current_profiles else
                               CORRECTED_VERSION if corrected_profiles else VERSION),
            "taxonomy_version": curation["taxonomy_version"],
            "source_snapshot_sha256": snapshot_sha256, "source_metric_profiles": baseline_profiles,
            "aggregation": "unweighted per independently observed edition; population dispersion across works only",
            "scientific_boundary": {"class": "private_curator_declared_descriptive_extension",
                                    "public_release_ready": False, "rights_independently_verified": False,
                                    "fantlab_parity": False, "m2_source_matched": 0,
                                    "no_source_text": True}, "tags": output}


def _unique_keys(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def _reject_constant(value):
    raise ValueError("non-finite JSON constant")


def _read_json_object(path, description):
    from .analyze import MAX_ANALYSIS_BYTES, _read_bounded_regular_file
    raw = _read_bounded_regular_file(path, MAX_ANALYSIS_BYTES, description)
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys,
                     parse_constant=_reject_constant)
    if type(doc) is not dict:
        raise ValueError("expected JSON object")
    return raw, doc


def main(argv=None):
    parser = argparse.ArgumentParser(description="Source-free private curated tag profiles (M2 0/5; not public-ready)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path, help="source-free measured-edition snapshot JSON")
    source.add_argument("--bundled-snapshot", choices=("historical", "expanded"),
                        help="use exact installed Reader measurements without a checkout")
    parser.add_argument("--curation", type=Path, help="explicit rights and tag evidence catalog JSON")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--corrected-profiles", action="store_true",
                      help="v2: correct exact reviewed Reader input; refuse mixed profiles")
    mode.add_argument("--current-anna-receipt", type=Path,
                      help="v3: exact reviewed Anna replay JSON, required for current report replay too")
    mode.add_argument("--bundled-current", action="store_true",
                      help="v3: use the same verified current receipt from the installed Reader")
    parser.add_argument("--report", type=Path, help="replay a saved private tag profile JSON; no snapshot or curation required")
    parser.add_argument("--format", choices=("json", "html", "csv"), default="json",
                         help="private derived report format; JSON remains the default")
    parser.add_argument("--output", type=Path, help="create a new local report; never overwrite")
    args = parser.parse_args(argv)
    if args.report is not None:
        if (args.snapshot is not None or args.bundled_snapshot is not None
                or args.curation is not None or args.corrected_profiles):
            parser.error("--report cannot be combined with a snapshot, --curation or --corrected-profiles")
    elif (args.snapshot is None and args.bundled_snapshot is None) or args.curation is None:
        parser.error("provide --report or a snapshot and --curation")
    try:
        if args.bundled_current:
            from .reader_current_snapshot import packaged_anna_receipt
            anna_receipt = packaged_anna_receipt()
        else:
            anna_receipt = (_read_json_object(args.current_anna_receipt, "current Anna receipt")[0]
                            if args.current_anna_receipt is not None else None)
        if args.report is not None:
            from .tag_profile_html import _validated
            _, result = _read_json_object(args.report, "private tag report")
            # Validate even JSON-to-JSON replay. V2 additionally recomputes
            # pinned aggregate statistics; neither version authenticates curation.
            _validated(result, anna_receipt=anna_receipt)
        else:
            if args.bundled_snapshot is not None:
                from .measured_pair import (SNAPSHOT_BLOB, EXPANDED_SNAPSHOT_BLOB,
                                            packaged_snapshot, packaged_expanded_snapshot)
                from .reader_snapshot import git_blob
                expanded = args.bundled_snapshot == "expanded"
                raw = packaged_expanded_snapshot() if expanded else packaged_snapshot()
                if git_blob(raw) != (EXPANDED_SNAPSHOT_BLOB if expanded else SNAPSHOT_BLOB):
                    raise ValueError("installed snapshot digest mismatch")
                snapshot = json.loads(raw, object_pairs_hook=_unique_keys,
                                      parse_constant=_reject_constant)
            else:
                raw, snapshot = _read_json_object(args.snapshot, "snapshot")
            _, curation = _read_json_object(args.curation, "curation")
            if anna_receipt is not None:
                result = build_current_tag_profiles(raw, curation, anna_receipt)
            elif args.corrected_profiles:
                result = build_corrected_tag_profiles(raw, curation)
            else:
                result = build_tag_profiles(snapshot, curation, snapshot_sha256=sha256(raw).hexdigest())
        if args.format == "html":
            from .tag_profile_html import render_tag_profiles_html
            rendered = render_tag_profiles_html(result, anna_receipt=anna_receipt)
        elif args.format == "csv":
            from .tag_profile_csv import render_tag_profiles_csv
            rendered = render_tag_profiles_csv(result, anna_receipt=anna_receipt)
        else:
            rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output is None:
            print(rendered, end="")
        else:
            with args.output.open("x", encoding="utf-8") as output:
                output.write(rendered)
    except FileExistsError:
        parser.error("output already exists; never overwrite a previous profile")
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        if args.corrected_profiles and isinstance(exc, ValueError):
            if str(exc) == "incompatible analysis profiles":
                parser.error("incompatible analysis profiles; select one compatible group per report")
            if str(exc) == "unrecognized historical Reader snapshot":
                parser.error("corrected profiles require exact reviewed Reader snapshot bytes")
        parser.error("invalid source-free evidence input or destination; no book text processed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
