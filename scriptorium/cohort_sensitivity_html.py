"""Self-contained private presentation of a freshly built cohort diagnostic."""
from html import escape

from .cohort_sensitivity import MEMBERS, CORRECTED_VERSION, CURRENT_VERSION

LABELS = {
    "anna": "Anna Karenina", "resurrection": "Resurrection",
    "waves": "Running on Waves", "road": "Road to Nowhere",
    "karamazov": "The Brothers Karamazov", "humiliated": "Humiliated and Insulted",
    "oblomov": "Oblomov", "hyperboloid": "The Hyperboloid of Engineer Garin",
}
METRIC_LABELS = {
    "fantlab.general.mean_word_length_chars": "Mean word length",
    "fantlab.general.mean_sentence_length_chars": "Mean sentence length",
    "fantlab.dialogue.share_percent": "Dialogue share",
    "fantlab.punctuation.comma.per_1000_words": "Comma rate",
    "fantlab.punctuation.dash.per_1000_words": "Dash rate",
}
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f1e8;color:#28241f;font:1rem/1.6 system-ui,sans-serif}
main{max-width:68rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h1{font-size:clamp(2rem,5vw,3.2rem);margin:.3em 0}
h2{font-size:1.7rem}h3{font-size:1.3rem;margin:0 0 .4rem}
.eyebrow{letter-spacing:.08em;text-transform:uppercase;font-size:.8rem;font-weight:700;color:#5a493b}
.notice{border-left:4px solid #875a31;background:#fff9ed;padding:1rem;margin:1.5rem 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,29rem),1fr));gap:1rem}
.metric{min-width:0;background:#fffdf8;border:1px solid #cfc5b5;border-radius:.5rem;padding:1rem}
.means{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.75rem;margin:.75rem 0}
.means div{border-top:2px solid #79664f;padding:.5rem 0;min-width:0}
.means strong{display:block;font-size:clamp(1rem,3vw,1.4rem);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.unit,.muted{color:#5d5145;font-size:.9rem}
table{width:100%;border-collapse:collapse;table-layout:fixed;margin:.5rem 0;font-size:.9rem}
caption{text-align:left;font-weight:700;margin:.5rem 0}th,td{text-align:left;vertical-align:top;padding:.4rem;border-bottom:1px solid #d6cec1;overflow-wrap:anywhere}
td:last-child,th:last-child{text-align:right;font-variant-numeric:tabular-nums;width:42%}
summary{cursor:pointer;font-weight:700;padding:.65rem 0}summary:focus-visible{outline:2px solid #694525;outline-offset:3px}
code{overflow-wrap:anywhere;word-break:break-word}li{margin:.25rem 0}
@media print{body{background:white;color:black}main{padding:0}.grid{display:block}.metric{margin:0 0 1rem;border:1px solid #aaa}.means strong{font-size:1.1rem}h3,caption{break-after:avoid}tr{break-inside:avoid}}
"""


def _number(value):
    return f"{value:.6f}"


def _range(values):
    return " – ".join(_number(value) for value in values)


def _table(caption, rows):
    content = "".join(
        f'<tr><th scope="row">{escape(label)}</th><td>{_number(value)}</td></tr>'
        for label, value in rows
    )
    return (f'<table><caption>{escape(caption)}</caption><thead><tr>'
            '<th scope="col">Excluded / observed item</th><th scope="col">Value</th>'
            f'</tr></thead><tbody>{content}</tbody></table>')


def render_built_receipt(receipt):
    """Render only the result of build_receipt; this is not a saved-report input API."""
    works = receipt["works"]
    corrected = receipt["schema_version"] == CORRECTED_VERSION
    if receipt["schema_version"] == CURRENT_VERSION:
        profile_notice = ('<p class="notice">Current v3: eight compatible works, including the reviewed '
                          'current Anna Karenina replay. The dash measurement changes; the other selected '
                          'observations and historical reports are preserved.</p>')
        provenance = ('<p>Historical snapshot Git blob: <code>' +
                      escape(receipt["source_snapshot_git_blob_sha1"]) +
                      '</code></p><p>Current snapshot Git blob: <code>' +
                      escape(receipt["current_snapshot_git_blob_sha1"]) +
                      '</code></p><p>Current Anna receipt Git blob: <code>' +
                      escape(receipt["anna_current_receipt_git_blob_sha1"]) +
                      '</code></p><p>Original snapshot SHA-256: <code>' +
                      escape(receipt["source_snapshot_sha256"]) + '</code></p>')
    elif corrected:
        profile_notice = ('<p class="notice">Corrected v2: seven compatible works. Anna Karenina is explicitly excluded: '
                          'its historical metrics-v3 / punctuation-v1 differ from the selected v4/v2 measurements. '
                          'This changes membership, not measurements.</p>')
        provenance = ('<p>Historical snapshot Git blob: <code>' + escape(receipt["source_snapshot_git_blob_sha1"]) +
                      '</code></p><p>Corrected snapshot Git blob: <code>' +
                      escape(receipt["corrected_snapshot_git_blob_sha1"]) + '</code></p><p>Original snapshot SHA-256: <code>' +
                      escape(receipt["source_snapshot_sha256"]) + '</code></p>')
    else:
        profile_notice = ('<p class="notice">Historical v1: Anna Karenina was measured with metrics-v3 / punctuation-v1. '
                          'The retained averages mix incompatible profiles and must not be interpreted as same-profile evidence. '
                          'Use --corrected-profiles for the fixed seven-work subset.</p>')
        provenance = ""
    authors = {group: name for group, name in MEMBERS.values()}
    sections = []
    for metric in receipt["metrics"]:
        key = metric["id"]
        unit = escape(metric["unit"])
        label = METRIC_LABELS[key]
        observations = _table("Individual observations · " + metric["unit"],
                              [(LABELS[row["key"]], row["observations"][key]) for row in works])
        work_folds = _table("Leave one work out · " + metric["unit"],
                            [(LABELS[k], v) for k, v in metric["leave_one_work_out_means"].items()])
        author_folds = _table("Leave one author group out · " + metric["unit"],
                              [(authors[k], v) for k, v in metric["leave_one_author_group_out_means"].items()])
        sections.append(
            f'<section class="metric" aria-label="{label}"><h3>{label}</h3>'
            f'<p class="unit">{unit} · {metric["observed_works"]} works / {metric["observed_author_groups"]} author groups</p>'
            '<div class="means"><div>Equal work weight'
            f'<strong>{_number(metric["mean_per_work"])}</strong></div><div>Equal author-group weight'
            f'<strong>{_number(metric["mean_per_author_group"])}</strong></div></div>'
            '<p>Leave one work out: <strong>'
            f'{_range(metric["leave_one_work_out_range"])}</strong><br>'
            'Leave one author group out: <strong>'
            f'{_range(metric["leave_one_author_group_out_range"])}</strong></p>'
            f'<details><summary>All observations and exclusion folds</summary>{observations}{work_folds}{author_folds}</details></section>'
        )
    membership = "".join(
        f'<li><strong>{escape(LABELS[row["key"]])}</strong> — '
        f'{escape(authors[row["author_group"]])} · {row["characters_including_spaces"]:,} characters'
        f'<br><small>Edition: <code>{escape(row["edition_id"])}</code> · Body SHA-256: '
        f'<code>{escape(row["source_sha256"])}</code></small></li>'
        for row in works
    )
    profiles = "".join(f'<li><code>{escape(k)}: {escape(v)}</code></li>'
                       for k, v in sorted(receipt["source_metric_profiles"].items()))
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Private cohort weighting · Scriptorium</title><style>' + CSS + '</style></head>'
        '<body><main><p class="eyebrow">Scriptorium · private research diagnostic</p>'
        '<h1>How author representation changes the averages</h1>'
        f'<p>{len(works)} measured Russian originals · {len(set(row["author_group"] for row in works))} author groups · five metrics</p>'
        + profile_notice + '<p class="notice">Selected, nonrandom cohort; not a confirmed genre, rights clearance, '
        'public Reader release or FantLab parity. Exclusion ranges are descriptive sensitivity, '
        'not confidence intervals or causal author effects.</p>'
        '<p>Equal work weight averages every book once. Equal author-group weight averages books '
        'within each author group first, then weights the groups equally. Exclusion folds remove '
        'one work or one whole author group respectively before recomputing that mean.</p>'
        '<h2>Compare weighting choices</h2><div class="grid">' + "".join(sections) + '</div>'
        '<h2>Selected editions</h2><ul>' + membership + '</ul>'
        '<h2>Reproducibility</h2><p>Snapshot SHA-256: <code>' +
        escape(receipt["snapshot_sha256"]) + '</code></p>' + provenance + '<p>Measurement profiles:</p><ul>' +
        profiles + '</ul><p>Canonical JSON generated from the same snapshot contains the full precision '
        'source observations, identifiers and rounded summaries. No book text is included.</p></main></body></html>\n'
    )
