"""Standalone, source-free presentation of freshly computed private frequency bands."""
from html import escape


def render_html(report: dict) -> str:
    """Compare two separate denominators on explicit common 0–100 scales."""
    def e(value):
        return escape(str(value), quote=True)

    parts = ['''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium | Lexical frequency bands</title>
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

th:first-child{width:24%}
td meter{display:block}
</style></head><body><main>
<p class="eyebrow">Scriptorium | Private local analysis</p>
<h1>Lexical frequency bands</h1>
<div class="note"><strong>Descriptive extension | Corpus admission NOT_VERIFIED | Not cleared for publication</strong>''',
             f'<p>{e(report["scientific_boundary"])}</p></div>',
             '<p>Compare normalized surface forms grouped by their number of occurrences. Each meter uses the same 0–100% scale. Absolute occurrence bands depend on input length; this is not a quality score. No dictionary is used.</p>']
    for side, label in (("left", "Left text"), ("right", "Right text")):
        w = report[side]
        parts.append(f'<p><strong>{label}:</strong> {e(w["distinct_forms"])} distinct forms; '
                     f'{e(w["word_tokens"])} word tokens ({e(w["status"])}).</p>')
    for field, count, heading, denominator in (
        ("type_share_percent", "distinct_forms", "Distinct form shares", "all distinct forms"),
        ("token_share_percent", "word_tokens", "Word token shares", "all word tokens"),
    ):
        parts.append(f'<section data-denominator="{field}"><h2>{heading}</h2>'
                     f'<p>Denominator: {denominator} in each input. A missing share is not zero.</p>'
                     f'<table><caption>{heading} by occurrence band (%)</caption>'
                     '<thead><tr><th scope="col">Occurrences per form</th>'
                     '<th scope="col">Left text</th><th scope="col">Right text</th></tr></thead><tbody>')
        for a, b in zip(report["left"]["bands"], report["right"]["bands"], strict=True):
            band = e(a["occurrences_per_form"])
            parts.append(f'<tr><th scope="row">{band}</th>')
            for side, label, row in (("left", "Left text", a), ("right", "Right text", b)):
                share = row[field]
                cell = (f'<td data-side="{side}" data-band="{band}">'
                        f'<span>{e(row[count])}</span> / ')
                if share is None:
                    parts.append(cell + 'Not measured</td>')
                else:
                    value = f"{share:.6f}"
                    parts.append(cell + f'{value}%<meter min="0" max="100" value="{value}" '
                                 f'aria-label="{label}, {band} occurrences: {heading}" '
                                 f'aria-valuetext="{value}%">{value}%</meter></td>')
            parts.append('</tr>')
        parts.append('</tbody></table></section>')
    parts.append('<h2>Input evidence</h2><div class="cards">')
    for side, label in (("left", "Left text"), ("right", "Right text")):
        w = report[side]
        note = ("Length floor met; admission unverified." if w["meets_300000_character_floor"]
                else "Below 300,000 characters; short-text limitation.")
        parts.append(f'<article><h3>{label}</h3><p>{e(w["characters_including_spaces"])} characters '
                     f'including spaces. {note}</p><p>Normalized SHA-256: '
                     f'<code>{e(w["normalized_sha256"])}</code></p></article>')
    parts.append('</div><h2>Method and limitations</h2><p>Profiles: ' + "; ".join(
        f'<code>{e(report[key])}</code>' for key in ("profile", "normalization_profile", "vocabulary_profile")) +
        '.</p><p>Only aggregate counts and whole-input hashes are included; no source forms, file paths or form-level hashes.</p>'
        '</main></body></html>')
    return "\n".join(parts) + "\n"
