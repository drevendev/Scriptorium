"""Standalone presentation of the retained punctuation denominator diagnostic."""
from html import escape


_FIELDS = (
    ("mark", "Mark"), ("scriptorium_events", "Events"),
    ("fantlab_displayed_rate", "FantLab"), ("native_rate", "Native"),
    ("fixed_event_rate", "Fixed events"), ("native_signed_gap", "Native gap"),
    ("fixed_event_signed_gap", "Fixed gap"), ("absolute_gap_change", "Outcome"),
)


def render_html(report: dict) -> str:
    def e(value):
        return escape(str(value), quote=True)

    parts = ['''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium · Punctuation denominator sensitivity</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f2e9;color:#262b2c;font:1rem/1.55 system-ui,sans-serif}
main{max-width:76rem;margin:auto;padding:clamp(1rem,4vw,3rem)}h1,h2,h3{font-family:Georgia,serif;line-height:1.2}
h1{font-size:clamp(2rem,5vw,3rem);margin:.3em 0}.eyebrow{letter-spacing:.08em;text-transform:uppercase;font-size:.85rem}
.note{border-left:4px solid #95662d;background:#fffaf0;padding:.6rem 1rem}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12rem),1fr));gap:.75rem}
article{background:white;border:1px solid #d5cec2;border-radius:.5rem;padding:1rem;min-width:0}article p{margin:.25rem 0}.value{font-size:1.7rem;font-weight:bold;font-variant-numeric:tabular-nums}
section{margin-block:2rem}code{overflow-wrap:anywhere}a{color:#245e55}a:focus-visible,.scroll:focus-visible{outline:3px solid #245e55;outline-offset:3px}
.scroll{overflow-x:auto;border:1px solid #d5cec2;background:white}table{width:100%;border-collapse:collapse;min-width:45rem;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:bold;padding:.7rem}th,td{text-align:right;padding:.45rem;border-bottom:1px solid #d5cec2;vertical-align:top}th:first-child{text-align:left;overflow-wrap:anywhere}@media screen{th:first-child{white-space:nowrap;overflow-wrap:normal}}thead{background:#e8e4da}tbody th{font-weight:500}
@media print{body{background:white;font-size:9pt}main{max-width:none;padding:0}.scroll{overflow:visible}table{min-width:0;table-layout:fixed}th,td{padding:.2rem;overflow-wrap:anywhere}thead{display:table-header-group}tr{break-inside:avoid}.cards{display:block}article{break-inside:avoid}}
</style></head><body><main>
<p class="eyebrow">Scriptorium · Retained evidence</p>
<h1>Punctuation denominator sensitivity</h1>
<div class="note"><strong>Diagnostic only · FantLab input identity unknown · Not parity</strong>''',
             f'<p>{e(report["method"])}</p></div>',
             '<p>All rates and signed gaps are occurrences per 1,000 words. Signed gap = rate minus displayed FantLab rate. Outcomes use unrounded rational absolute gaps; rates are displayed to six decimals.</p>',
             f'<h2>Across {len(report["works"])} retained works</h2><div class="cards">']
    for key, label in (("NARROWER", "Gap narrowed"), ("WIDER", "Gap widened"), ("UNCHANGED", "Unchanged")):
        parts.append(f'<article><p>{label}</p><p class="value">{e(report["summary"][key])}</p></article>')
    parts.append('</div><h2>All observations by work</h2><p>On narrow screens, scroll each table horizontally; keyboard users can focus the table region.</p>')
    for index, work in enumerate(report["works"], 1):
        heading = f'work-{index}'
        parts.append(f'<section><h3 id="{heading}">{e(work["title"])}</h3>'
                     f'<p>Words: {e(work["native_words"])} native; {e(work["fantlab_displayed_words"])} displayed FantLab.</p>'
                     f'<p>Reference: <code>{e(work["fantlab_url"])}</code> ({e(work["fantlab_analysis_date"])}). '
                     f'Receipt Git blob: <code>{e(work["receipt_git_blob"])}</code>. '
                     f'Body SHA-256 ({"raw" if work["id"] == "waves" else "normalized"}): <code>{e(work["body_sha256"])}</code>.</p>')
        if "reference_observed_date" in work:
            reference_url = (f'<a href="https://fantlab.ru/work44824/lp">{e(work["reference_observed_url"])}</a>'
                             if work["id"] == "hyperboloid" else f'<code>{e(work["reference_observed_url"])}</code>')
            parts.append(f'<p>Separate reference observed {e(work["reference_observed_date"])}: '
                         f'{reference_url}.</p>')
        parts.append(f'<div class="scroll" role="region" aria-labelledby="{heading}" tabindex="0"><table>'
                     f'<caption>{e(work["title"])} · rates per 1,000 words</caption><thead><tr>')
        parts.extend(f'<th scope="col">{label}</th>' for _, label in _FIELDS)
        parts.append('</tr></thead><tbody>')
        for row in work["rows"]:
            parts.append(f'<tr><th scope="row">{e(row["mark"])}</th>' + ''.join(
                f'<td>{e(row[key])}</td>' for key, _ in _FIELDS[1:]) + '</tr>')
        parts.append('</tbody></table></div></section>')
    parts.append(f'<p>Profile: <code>{e(report["punctuation_profile"])}</code>. '
                 f'Schema: <code>{e(report["schema_version"])}</code>. '
                 f'Rounding evidence: {e(report["rounding_evidence"])}. '
                 f'M2 source-matched passes: {e(report["m2_source_matched_pass_count"])}.</p></main></body></html>')
    return '\n'.join(parts) + '\n'


def render_public_html(report: dict) -> str:
    """Project reviewed scopes separately; keep the six-work evidence unchanged."""
    nav = "<nav aria-label=\"Reader\" style=\"display:flex;flex-wrap:wrap;gap:1rem\"><a style=\"display:inline-flex;align-items:center;min-height:44px\" href=\"./index.html\">← Reader</a><a style=\"display:inline-flex;align-items:center;min-height:44px\" href=\"./punctuation-gap-hyperboloid.html\">Hyperboloid · 14 more observations</a><a style=\"display:inline-flex;align-items:center;min-height:44px\" download href=\"./assets/punctuation-gap.json\">Download all 84 observations (JSON)</a></nav>"
    html = render_html(report)
    if [work["id"] for work in report["works"]] == ["hyperboloid"]:
        nav = "<nav aria-label=\"Reader\" style=\"display:flex;flex-wrap:wrap;gap:1rem\"><a style=\"display:inline-flex;align-items:center;min-height:44px\" href=\"./punctuation-gap.html\">← Six-work report</a><a style=\"display:inline-flex;align-items:center;min-height:44px\" download href=\"./assets/punctuation-gap-hyperboloid.json\">Download 14 observations (JSON)</a></nav>"
        html = html.replace("<h2>Across 1 retained works</h2>", "<h2>Across 1 retained work</h2>", 1)
    return html.replace("<main>", "<main>\n" + nav, 1)
