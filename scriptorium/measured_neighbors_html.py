"""Standalone presentation of a freshly built, pinned metric-neighbor report."""
from html import escape

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f5f1e8;color:#28241f;font:1rem/1.55 system-ui,sans-serif}
main{max-width:65rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}
h1{font-size:clamp(2rem,5vw,3rem);margin:.3em 0}
.eyebrow{font-weight:700;color:#5a493b;letter-spacing:.06em;text-transform:uppercase;font-size:.8rem}
.notice{border-left:4px solid #875a31;background:#fff9ed;padding:1rem}
section{margin:1.8rem 0}table{width:100%;table-layout:fixed;border-collapse:collapse;font-size:.9rem}
caption{text-align:left;font-weight:bold;margin:.5rem 0}
th,td{padding:.45rem .25rem;text-align:left;vertical-align:top;border-bottom:1px solid #d6cec1;overflow-wrap:anywhere}
th[scope=col]{background:#e8dfd1}code{overflow-wrap:anywhere}td{font-variant-numeric:tabular-nums}
dt{font-weight:700}dd{margin:0 0 .6rem;overflow-wrap:anywhere}
details{border-top:1px solid #cfc5b5;padding:.5rem 0}
summary{cursor:pointer;min-height:44px;padding:.6rem 0;font-weight:700}
summary:focus-visible{outline:2px solid #694525;outline-offset:3px}
.mobile-label{display:none}
.cell-value{min-width:0;overflow-wrap:anywhere}
.ranking-table th[scope=col]:first-child{width:14%}
.ranking-table th[scope=col]:nth-child(2){width:56%}
.ranking-table th[scope=col]:last-child{width:30%}
@media screen and (max-width:40rem){
  .stacked-table,.stacked-table caption,.stacked-table tbody,.stacked-table tbody tr{display:block;width:100%}
  .stacked-table thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
  .stacked-table tbody tr{margin-bottom:.75rem;border:1px solid #d6cec1;background:#fff9ed}
  .stacked-table tbody th{display:block;padding:.6rem .65rem;background:#e8dfd1}
  .stacked-table td{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:.5rem;padding:.45rem .65rem}
  .stacked-table td:last-child{border-bottom:0}
  .stacked-table .mobile-label{display:block;font-weight:600;color:#5a493b}
}
@media print{body{background:white;color:black}main{padding:0}tr{break-inside:avoid}h2,h3,caption{break-after:avoid}}
"""
LABELS = {
    "fantlab.dialogue.share_percent": "Dialogue share",
    "fantlab.general.mean_sentence_length_chars": "Sentence length",
    "fantlab.punctuation.comma.per_1000_words": "Comma rate",
}


def _e(value):
    return escape(str(value), quote=True)


def _name(book):
    translator = book["translator"]
    name = book["display_title"] + " — " + book["display_author"]
    if translator:
        name += " / translator: " + translator["name"]
    return _e(name)


def _table(caption, headers, rows, *, stacked=False):
    # Explicit table roles retain header associations when small-screen CSS
    # changes the visual display of rows and cells. Duplicate labels are visual only.
    kind = "stacked-table" if stacked else "ranking-table"
    def cell_html(header, cell):
        label = ('<span class="mobile-label" aria-hidden="true">' + _e(header)
                 + '</span>') if stacked else ""
        return '<td role="cell">' + label + '<span class="cell-value">' + cell + '</span></td>'
    return (
        '<table role="table" class="' + kind + '"><caption>' + _e(caption)
        + '</caption><thead role="rowgroup"><tr role="row">'
        + "".join('<th scope="col" role="columnheader">' + _e(h) + '</th>' for h in headers)
        + '</tr></thead><tbody role="rowgroup">'
        + "".join('<tr role="row"><th scope="row" role="rowheader">' + row[0] + '</th>'
                  + "".join(cell_html(header, cell)
                            for header, cell in zip(headers[1:], row[1:])) + '</tr>'
                  for row in rows)
        + '</tbody></table>'
    )


def _value(value):
    return "NOT_RUN" if value is None else _e(value)


def _verdict(value):
    return "NOT_RUN" if value is None else ("Yes" if value else "No")


def render_html(report):
    """Render build_report output only; do not accept arbitrary saved reports."""
    anchor = report["anchor"]
    editions = {anchor["key"]: anchor}
    rows = [(_name(anchor), *(_value(m["anchor_value"]) for m in report["metrics"]), "Anchor")]
    for item in report["neighbors"]:
        book = item["edition"]
        editions[book["key"]] = book
        rows.append((_name(book), *map(_value, item["values"]), _e(item["distance"])))
    baseline = _table("Anchor and ranked compatible editions",
                      ("Edition", "Dialogue (%)", "Sentence (characters)",
                       "Commas / 1000 words", "Distance"), rows, stacked=True)
    sensitivity = ""
    if "sensitivity" in report:
        audit = report["sensitivity"]
        folds = []
        for fold in audit["folds"]:
            ranked = []
            for rank, item in enumerate(fold["neighbors"], 1):
                book = item["edition"]
                editions[book["key"]] = book
                ranked.append((str(rank), _name(book), _e(item["distance"])))
            mid = fold["omitted_metric_id"]
            folds.append('<h3>Without ' + _e(LABELS[mid]) + '</h3><p>Status: '
                         + _e(fold["status"]) + '</p>'
                         + (_table("Ranking without " + LABELS[mid],
                                   ("Rank", "Edition", "Distance"), ranked)
                            if ranked else '<p>No ranking available.</p>'))
        sensitivity = ('<section><h2>Metric sensitivity</h2><p>' + _e(audit["method"])
                       + '</p><p>Status: ' + _e(audit["status"])
                       + '</p><p>First neighbor retained in all folds: <strong>'
                       + _verdict(audit["baseline_top1_retained_in_all_folds"])
                       + '</strong>. Top-three membership retained in all folds (ignoring order): <strong>'
                       + _verdict(audit["baseline_top3_membership_retained_in_all_folds"])
                       + '</strong>.</p>' + "".join(folds) + '</section>')
    if "pool_sensitivity" in report:
        from .neighbor_pool_sensitivity import summary
        audit = report["pool_sensitivity"]
        def edition_name(key):
            return _name(editions[key]) if key is not None else "NOT_RUN"
        rows = [(edition_name(f["omitted_key"]), edition_name(f["fixed_first_key"]),
                 edition_name(f["recomputed_first_key"]), _value(f["max_rank_shift"]), _e(f["status"]))
                for f in audit["folds"]]
        sensitivity += ('<section><h2>Catalogue sensitivity</h2><p>' + _e(audit["method"])
                        + '</p><p>Status: ' + _e(audit["status"]) + '</p><p><strong>'
                        + _e(summary(audit)) + '</strong></p>'
                        + (_table("Leave-one-edition-out results", ("Omitted edition", "Fixed-scale first", "Recomputed first", "Max rank shift", "Status"), rows, stacked=True)
                           if rows else '<p>No eligible folds.</p>') + '</section>')
    provenance = []
    for book in editions.values():
        fields = [("Edition key", book["key"]), ("Edition ID", book["edition_id"]),
                  ("Body SHA-256", book["source_sha256"]), ("Evidence blob SHA-1", book["blob_sha1"]),
                  ("Evidence URL", book["evidence_url"])]
        fields.extend(("Profile " + k, v) for k, v in sorted(book["profiles"].items()))
        provenance.append('<h3>' + _name(book) + '</h3><dl>'
                          + "".join('<dt>' + _e(k) + '</dt><dd><code>' + _e(v)
                                    + '</code></dd>' for k, v in fields) + '</dl>')
    pool = lambda key: _e(", ".join(report[key]) or "none")
    ranges = report["ranges"]
    range_table = (
        _table("Exact normalization ranges (rational values)",
               ("Metric", "Minimum", "Maximum"),
               [(_e(LABELS[m["id"]]), _e(v["minimum"]), _e(v["maximum"]))
                for m, v in zip(report["metrics"], ranges)], stacked=True)
        if ranges is not None else '<p>Normalization ranges unavailable.</p>'
    )
    current_evidence = ""
    if "anna_current_receipt_url" in report:
        current_evidence = (
            '<p>Snapshot mode: current Anna replay (not historical measurements).</p>'
            '<p>Current Anna receipt: <code>' + _e(report["anna_current_receipt_url"])
            + '</code></p><p>Current Anna receipt blob: <code>'
            + _e(report["anna_current_receipt_git_blob_sha1"]) + '</code></p>')
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Metric neighbors · Scriptorium</title><style>' + CSS + '</style></head>'
        '<body><main><p class="eyebrow">Scriptorium · measured editions</p>'
        '<h1>Metric neighbors</h1><p>' + _name(anchor) + '</p>'
        '<p class="notice">' + _e(report["scientific_boundary"])
        + '. Descriptive metric distance, not authorship, quality or statistical confidence. '
        'No book text included.</p><section><h2>Compatible comparison</h2><p>Status: <strong>'
        + _e(report["status"]) + '</strong></p><p>' + _e(report["method"])
        + '</p><p>Smaller dimensionless distance means closer on these three metrics only.</p>'
        + ('<p>No ranked compatible peers.</p>' if not report["neighbors"] else '')
        + baseline + '</section>' + sensitivity
        + '<section><h2>Comparison pool and evidence</h2><p>Compatible complete pool (including anchor if eligible): '
        + pool("pool_keys") + '</p><p>Excluded mixed profiles: ' + pool("excluded_mixed_profile_keys")
        + '</p><p>Excluded missing metrics: ' + pool("excluded_missing_keys") + '</p>'
        + range_table + '<p>Historical snapshot: <code>' + _e(report["source_snapshot_git_blob_sha1"])
        + '</code></p><p>Corrected snapshot: <code>' + _e(report["snapshot_git_blob_sha1"])
        + '</code></p><p>Profile correction: <code>' + _e(report["profile_correction_evidence_url"])
        + '</code></p>' + current_evidence + '<details><summary>Edition identities and measurement profiles</summary>'
        + "".join(provenance) + '</details></section></main></body></html>\n'
    )
