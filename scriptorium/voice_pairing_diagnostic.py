"""Exact balanced-pairing sensitivity of the current six-book rhythm diagnostic.

Descriptive comparison only; books are not exchangeable random samples. No
classifier, p-value, external validation, corpus admission or FantLab parity.
"""
from collections import Counter
import json
from math import fsum


def _pairings(indices):
    if not indices:
        yield ()
        return
    first, *rest = indices
    for partner in rest:
        remaining = tuple(i for i in rest if i != partner)
        for tail in _pairings(remaining):
            yield ((first, partner),) + tail


def _score_pairing(values, weights, pairs):
    hits = ties = 0
    for i, observation in enumerate(values):
        distances = []
        for pair in pairs:
            training = [j for j in pair if j != i]
            denominator = sum(weights[j] for j in training)
            centroid = [
                fsum(weights[j] * values[j][k] for j in training) / denominator
                for k in range(len(observation))
            ]
            distances.append(fsum(
                0.0 if a + b == 0 else 2 * abs(a - b) / (a + b)
                for a, b in zip(observation, centroid)
            ) / len(observation))
        best = min(distances)
        winners = [j for j, d in enumerate(distances) if abs(d - best) < 1e-12]
        if len(winners) != 1:
            ties += 1
        elif i in pairs[winners[0]]:
            hits += 1
    return hits, ties


def build_pairing_diagnostic(raw: bytes, receipt: bytes) -> dict:
    """Use only the exact current-preview evidence and its fixed author cohort."""
    from .voice_profile import build_current_preview
    from .voice_holdout import build_current_holdout

    preview = build_current_preview(raw, receipt)
    baseline = build_current_holdout(raw, receipt)
    keys, values, weights = [], [], []
    for author in preview["authors"]:
        for index, work in enumerate(author["works"]):
            keys.append(work["key"])
            weights.append(work["word_weight"])
            values.append(tuple(m["per_work"][index]["value"] for m in author["metrics"]))
    if len(keys) != 6 or len(set(keys)) != 6:
        raise ValueError("unexpected six-book cohort")
    observed = ((0, 1), (2, 3), (4, 5))
    actual, actual_ties = _score_pairing(values, weights, observed)
    if (actual != baseline["summary"]["nearer_to_labelled_author"]
            or actual_ties != baseline["summary"]["ties"]):
        raise ValueError("current holdout baseline mismatch")
    rows = []
    for pairs in _pairings(tuple(range(6))):
        hits, ties = _score_pairing(values, weights, pairs)
        rows.append({
            "pairs": [[keys[i] for i in p] for p in pairs],
            "matching_folds": hits, "ties": ties,
            "actual_author_pairing": pairs == observed,
        })
    histogram = Counter(row["matching_folds"] for row in rows)
    return {
        "schema_version": "scriptorium-voice-balanced-pairings-v1",
        "source_snapshot_git_blob_sha1": baseline["source_snapshot_git_blob_sha1"],
        "current_snapshot_git_blob_sha1": baseline["current_snapshot_git_blob_sha1"],
        "anna_current_receipt_git_blob_sha1": baseline["anna_current_receipt_git_blob_sha1"],
        "method": baseline["method"],
        "actual_matching_folds": actual,
        "pairing_count": len(rows),
        "matching_fold_histogram": {str(k): histogram[k] for k in range(7)},
        "strictly_better_pairings": sum(row["matching_folds"] > actual for row in rows),
        "equal_pairings_including_actual": histogram[actual],
        "rows": rows,
        "scientific_boundary": {
            "class": "descriptive_fixed_cohort_pairing_sensitivity",
            "exchangeability_established": False,
            "p_value": None,
            "independent_external_validation": False,
            "m3_accepted": False,
            "m2_source_matched": 0,
            "no_source_text_committed": True,
        },
    }


def main():
    from .measured_pair import packaged_snapshot
    from .reader_current_snapshot import packaged_anna_receipt

    print(json.dumps(build_pairing_diagnostic(
        packaged_snapshot(), packaged_anna_receipt()
    ), sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
