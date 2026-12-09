"""Spreadsheet-friendly export of freshly computed private window aggregates."""
import csv
import io


METADATA = (
    "profile", "compatibility_status", "normalization_profile", "vocabulary_profile",
    "dictionary_dependency", "window_word_tokens", "window_step_tokens", "window_policy",
    "corpus_admission", "public_release_ready", "scientific_boundary",
    "right_minus_left_mean_forms",
)
WITNESS = ("normalized_sha256", "characters_including_spaces", "word_tokens",
           "distinct_forms", "meets_300000_character_floor")
SUMMARY = ("window_count", "sum_distinct_forms", "min_distinct_forms", "max_distinct_forms",
           "mean_distinct_forms", "status")
DISPERSION = ("sum_squared_distinct_forms", "population_sd_distinct_forms")
BASELINE = ("expected_distinct_forms", "mean_minus_expected_forms", "mean_minus_expected_percent")


def render_csv(report: dict) -> str:
    """Export two stable rows, keeping absent observations distinct from measured zero."""
    from .lexical_windows import DISPERSION_NOTE

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["side", *WITNESS, *SUMMARY, *METADATA,
                     "dispersion_profile", "dispersion_note", *DISPERSION,
                     "random_baseline_profile", "expectation_profile", "random_baseline_method",
                     "random_baseline_status", *BASELINE])
    baseline = report.get("random_baseline")
    for side in ("left", "right"):
        witness = report[side]
        summary = witness["summary"]
        dispersion = summary.get("dispersion", {})
        random = baseline[side] if baseline is not None else {}
        writer.writerow([side, *(witness[key] for key in WITNESS),
                         *(summary[key] for key in SUMMARY), *(report[key] for key in METADATA),
                         report.get("dispersion_profile"), DISPERSION_NOTE if dispersion else None,
                         *(dispersion.get(key) for key in DISPERSION),
                         baseline["profile"] if baseline else None,
                         baseline["expectation_profile"] if baseline else None,
                         baseline["method"] if baseline else None,
                         random.get("status", "NOT_REQUESTED"), *(random.get(key) for key in BASELINE)])
    return output.getvalue()
