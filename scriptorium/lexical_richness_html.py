"""Standalone private presentation of freshly computed equal-token richness."""
from html import escape


def render_html(report: dict) -> str:
    """Show exact aggregate values, with one shared meter scale per sample size."""
    def e(value):
        return escape(str(value), quote=True)

    parts = ['''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium | Equal-token lexical richness</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f2e9;color:#262b2c;font:1rem/1.55 system-ui,sans-serif}
main{max-width:60rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}h1{font-size:clamp(2rem,5vw,3rem);margin:.4em 0}
.eyebrow{font-size:.85rem;letter-spacing:.08em;text-transform:uppercase}
.note{border-left:4px solid #95662d;padding:.5rem 1rem;background:#fffaf0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr));gap:1rem}
article{background:white;border:1px solid #d5cec2;border-radius:.5rem;padding:1rem;min-width:0}
article h3{margin:.2em 0}meter{width:100%;height:1.25rem;accent-color:#2b625b}
table{width:100%;border-collapse:collapse;table-layout:fixed;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:bold;padding:.7rem 0}th,td{padding:.45rem;text-align:right;border-bottom:1px solid #d5cec2;overflow-wrap:anywhere;vertical-align:top}
th:first-child{text-align:left;width:38%}tbody th{font-weight:500}code{overflow-wrap:anywhere}
.status{font-size:.85rem;color:#465251;overflow-wrap:anywhere}
@media print{body{background:white}main{max-width:none;padding:0}.cards{display:block}article{margin:.4rem 0;break-inside:avoid}tr{break-inside:avoid}}
</style></head><body><main>
<p class="eyebrow">Scriptorium | Private local analysis</p>
<h1>Equal-token lexical richness</h1>
<div class="note"><strong>Descriptive extension | Corpus admission NOT_VERIFIED | Not cleared for publication</strong>''',
             f'<p>{e(report["scientific_boundary"])}</p></div>',
             '<p>Expected distinct normalized surface forms in a uniform sample of token positions without replacement. This is not a contiguous passage or a quality score. No dictionary is used.</p>',
             '<h2>Compare at equal sample sizes</h2><p>Each pair uses a scale from zero to its sample size. Scales differ between cards; compare the two texts within a card. A missing measurement is not zero.</p><div class="cards">']
    for row in report["rows"]:
        size = row["sample_word_tokens"]
        parts.append(f'<article><h3>{e(size)} word tokens</h3>'
                     '<table><caption>Expected distinct forms</caption><tbody>')
        for side, label in (("left", "Left text"), ("right", "Right text")):
            value = row[f"{side}_expected_distinct_forms"]
            if value is None:
                cell = 'Not measured (insufficient tokens)'
            else:
                number = f"{value:.6f}"
                cell = (f'{number}<meter min="0" max="{e(size)}" value="{number}" '
                        f'aria-label="{label}, {e(size)} sample tokens: expected distinct forms" '
                        f'aria-valuetext="{number} of {e(size)} forms">{number}</meter>')
            parts.append(f'<tr><th scope="row">{label}</th><td>{cell}</td></tr>')
        delta = row["right_minus_left_expected_forms"]
        difference = "Not measured" if delta is None else f"{delta:+.6f}" if delta else "0.000000"
        parts.append(f'<tr><th scope="row">Right minus left</th><td>{difference}</td></tr></tbody></table>'
                     f'<p class="status">{e(row["status"])}</p></article>')
    parts.append('</div><h2>Input evidence</h2><div class="cards">')
    for side, label in (("left", "Left text"), ("right", "Right text")):
        witness = report[side]
        note = ("Length floor met; admission unverified." if witness["meets_300000_character_floor"]
                else "Below 300,000 characters; short-text limitation.")
        parts.append(f'<article><h3>{label}</h3><table><caption>Whole-input counts</caption><tbody>')
        for field, name in (("characters_including_spaces", "Characters including spaces"),
                            ("word_tokens", "Word tokens"), ("distinct_forms", "Distinct forms")):
            parts.append(f'<tr><th scope="row">{name}</th><td>{e(witness[field])}</td></tr>')
        parts.append(f'</tbody></table><p>{note}</p><p>Normalized SHA-256: '
                     f'<code>{e(witness["normalized_sha256"])}</code></p></article>')
    parts.append('</div><h2>Method and limitations</h2><p>Profiles: ' + "; ".join(
        f'<code>{e(report[key])}</code>' for key in ("profile", "normalization_profile", "vocabulary_profile")) + '.</p>')
    parts.append(f'<p>Sampling: {e(report["sampling"])}.</p>'
                 '<p>Equal sample size does not control language, topic, edition, orthography or coverage. '
                 'Only aggregate observations and whole-input hashes are included; no source words, file paths or form frequencies.</p>'
                 '</main></body></html>')
    return "\n".join(parts) + "\n"
