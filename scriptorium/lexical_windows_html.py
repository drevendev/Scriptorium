"""Standalone, aggregate-only presentation for private contiguous windows."""
from html import escape

from .lexical_windows import DISPERSION_FIELDS, DISPERSION_NOTE, RANDOM_BASELINE_FIELDS, RANDOM_BASELINE_NOTE


def render_html(report: dict) -> str:
    """Render the same freshly computed report as JSON/Markdown, without scripts."""
    def e(value):
        return escape(str(value), quote=True)

    def shown(value):
        return "Not measured" if value is None else e(value)

    size = report["window_word_tokens"]
    parts = ['''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium · Contiguous lexical richness</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f2e9;color:#262b2c;font:1rem/1.55 system-ui,sans-serif}
main{max-width:60rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h1{font-size:clamp(2rem,5vw,3rem);margin:.4em 0}
.eyebrow{font-size:.85rem;letter-spacing:.08em;text-transform:uppercase}
.note{border-left:4px solid #95662d;padding:.5rem 1rem;background:#fffaf0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr));gap:1rem}
article{background:white;border:1px solid #d5cec2;border-radius:.5rem;padding:1rem;min-width:0}
article h3{margin:.2em 0}.value{font-size:1.5rem;font-weight:bold;font-variant-numeric:tabular-nums}
meter{width:100%;height:1.25rem;accent-color:#2b625b}
table{width:100%;border-collapse:collapse;table-layout:fixed;background:white;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:bold;padding:.7rem 0}th,td{padding:.5rem;text-align:right;border-bottom:1px solid #d5cec2;overflow-wrap:anywhere;vertical-align:top}
th:first-child{text-align:left;width:46%}thead{background:#e8e4da}tbody th{font-weight:500}
code{overflow-wrap:anywhere}small{color:#465251}
@media print{body{background:white}main{max-width:none;padding:0}.cards{display:block}article{margin:.4rem 0;break-inside:avoid}tr{break-inside:avoid}thead{display:table-header-group}}
</style></head><body><main>
<p class="eyebrow">Scriptorium · Private local analysis</p>
<h1>Contiguous lexical richness</h1>
<div class="note"><strong>Descriptive extension · Corpus admission NOT_VERIFIED · Not cleared for publication</strong>''',
             f'<p>{e(report["scientific_boundary"])}</p></div>',
             f'<p>Every complete window contains <strong>{e(size)} word tokens</strong>; step: {e(report["window_step_tokens"])} token. All normalized surface forms; no dictionary.</p>',
             f'<h2>Mean distinct forms per window</h2><p>Shared scale: 0–{e(size)} forms (the window size, not a quality score).</p><div class="cards">']
    for side, label in (("left", "Left text"), ("right", "Right text")):
        witness = report[side]
        summary = witness["summary"]
        mean = summary["mean_distinct_forms"]
        parts.append(f'<article><h3>{label}</h3>')
        if mean is None:
            parts.append('<p class="value">Not measured</p><p>INSUFFICIENT_TOKENS — no complete window.</p>')
        else:
            parts.append(f'<p class="value">{e(mean)} forms</p>'
                         f'<meter min="0" max="{e(size)}" value="{e(mean)}" '
                         f'aria-label="{label}: mean distinct forms per window" '
                         f'aria-valuetext="{e(mean)} of {e(size)} forms">{e(mean)} forms</meter>')
        parts.append(f'<p>{e(summary["window_count"])} complete windows · {e(witness["word_tokens"])} word tokens</p></article>')
    delta = report["right_minus_left_mean_forms"]
    difference = "Not measured" if delta is None else ("+" if delta > 0 else "") + str(delta) + " forms per window"
    parts.append(f'</div><p><strong>Right minus left:</strong> {e(difference)}.</p>'
                 '<p>A missing observation is not zero. Overlapping windows are dependent; this is not a statistical test.</p>'
                 '<h2>All observations</h2><table><caption>Aggregate measurements</caption>'
                 '<thead><tr><th scope="col">Observation</th><th scope="col">Left</th><th scope="col">Right</th></tr></thead><tbody>')
    fields = (("characters_including_spaces", "Characters including spaces"),
              ("word_tokens", "Word tokens"), ("distinct_forms", "Distinct forms in entire input"),
              ("window_count", "Complete windows"), ("sum_distinct_forms", "Sum of distinct-form counts"),
              ("min_distinct_forms", "Minimum forms per window"), ("max_distinct_forms", "Maximum forms per window"),
              ("mean_distinct_forms", "Mean forms per window"), ("status", "Status"))
    for field, label in fields:
        values = [report[side][field] if field in report[side] else report[side]["summary"][field]
                  for side in ("left", "right")]
        parts.append(f'<tr><th scope="row">{label}</th><td>{shown(values[0])}</td><td>{shown(values[1])}</td></tr>')
    if "dispersion_profile" in report:
        for field, label in DISPERSION_FIELDS:
            values = [report[side]["summary"]["dispersion"][field] for side in ("left", "right")]
            parts.append(f'<tr><th scope="row">{label}</th><td>{shown(values[0])}</td><td>{shown(values[1])}</td></tr>')
    baseline = report.get("random_baseline")
    if baseline is not None:
        for field, label in RANDOM_BASELINE_FIELDS:
            parts.append(f'<tr><th scope="row">{label}</th><td>{shown(baseline["left"][field])}</td>'
                         f'<td>{shown(baseline["right"][field])}</td></tr>')
    if "dispersion_profile" in report:
        parts.append('</tbody></table>')
        parts.append(f'<h2>Window dispersion</h2><p>{e(DISPERSION_NOTE)}</p>'
                     f'<p>Dispersion profile: <code>{e(report["dispersion_profile"])}</code>.</p>')
    if baseline is not None:
        if "dispersion_profile" not in report:
            parts.append('</tbody></table>')
        parts.append(f'<h2>Random-position baseline</h2><p>{e(RANDOM_BASELINE_NOTE)}</p>'
                     f'<p>Baseline profiles: <code>{e(baseline["profile"])}</code>; '
                     f'<code>{e(baseline["expectation_profile"])}</code>.</p>')
        parts.append('<h2>Input evidence</h2><div class="cards">')
    elif "dispersion_profile" in report:
        parts.append('<h2>Input evidence</h2><div class="cards">')
    else:
        parts.append('</tbody></table><h2>Input evidence</h2><div class="cards">')
    for side, label in (("left", "Left text"), ("right", "Right text")):
        witness = report[side]
        note = ("Length floor met; admission unverified." if witness["meets_300000_character_floor"]
                else "Below 300,000 characters; short-text limitation.")
        parts.append(f'<article><h3>{label}</h3><p>{note}</p><p>Normalized SHA-256: '
                     f'<code>{e(witness["normalized_sha256"])}</code></p></article>')
    parts.append('</div><p>Profiles: ' + "; ".join(f'<code>{e(report[key])}</code>' for key in
                 ("profile", "normalization_profile", "vocabulary_profile")) + '.</p>')
    parts.append('<p>Only aggregate observations and whole-input hashes are included; no source words, file paths or individual window observations.</p></main></body></html>')
    return "\n".join(parts) + "\n"
