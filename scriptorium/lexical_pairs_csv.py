"""Replay two independently reviewed, source-free public lexical receipts offline."""
from __future__ import annotations

import argparse
import csv
from decimal import Decimal, ROUND_HALF_EVEN
from hashlib import sha256
from html import escape
import io
import json
from pathlib import Path

from .analyze import LocalInputError, _read_bounded_regular_file, _write_new
from .grin_lexical_csv import PROJECTION_SHA256 as GRIN_SHA256, _unit

CROSS_SHA256 = "c79fc139f702cb7ec30ccadb6ea14d4b0272cfa28e884c151a78339a11d9d648"
MAX_BYTES = 64 * 1024
SCHEMA = "scriptorium-reviewed-lexical-pairs-csv-v1"
AGGREGATES = (
    "shared_form_count",
    "left_only_form_count",
    "right_only_form_count",
    "eligible_form_count",
    "excluded_rare_form_count",
    "balanced_form_count",
    "left_dominant_form_count",
    "right_dominant_form_count",
    "type_jaccard_percent",
    "token_distribution_overlap_percent",
    "jensen_shannon_divergence_bits",
    "left_dominant_token_share_percent",
    "right_dominant_token_share_percent"
,
)
DIFFERENCES = {
    "type_jaccard_percent": (6, "percentage_points"),
    "token_distribution_overlap_percent": (6, "percentage_points"),
    "jensen_shannon_divergence_bits": (4, "bits"),
}


def _load(payload: bytes, expected: str) -> dict:
    if len(payload) > MAX_BYTES or sha256(payload).hexdigest() != expected:
        raise ValueError("reviewed projection identity mismatch")
    return json.loads(payload, parse_float=Decimal)


def _scalar(value):
    return str(value).lower() if type(value) is bool else str(value)


def render_reviewed_pairs_csv(grin: bytes, cross: bytes) -> str:
    """No new source access or corpus/admission claim; only exact reviewed bytes."""
    left = _load(grin, GRIN_SHA256)
    right = _load(cross, CROSS_SHA256)
    rows = [["pair", "section", "field", "value", "unit", "status"],
            ["all", "export", "schema_version", SCHEMA, "", "metadata"]]
    for pair, doc, digest in (("grin", left, GRIN_SHA256), ("cross", right, CROSS_SHA256)):
        rows.append([pair, "report", "projection_sha256", digest, "", "metadata"])
        for section, values in (
            ("report", {k: v for k, v in doc.items() if k not in ("provenance", "works", "aggregate", "methodology")}),
            ("provenance", doc["provenance"]), ("left", doc["works"][0]),
            ("right", doc["works"][1]), ("methodology", doc["methodology"]),
        ):
            for key, value in values.items():
                rows.append([pair, section, key, _scalar(value), _unit(key), "metadata"])
        for key in AGGREGATES:
            present = key in doc["aggregate"]
            rows.append([pair, "aggregate", key, _scalar(doc["aggregate"][key]) if present else "NOT_RETAINED",
                         _unit(key), "measured" if present else "not_retained"])
    for key, (places, unit) in DIFFERENCES.items():
        delta = right["aggregate"][key] - left["aggregate"][key]
        delta = delta.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)
        rows.append(["cross_minus_grin", "difference", key, str(delta), unit, "derived_descriptive"])
    # All fields are frozen, except the computed numeric differences. Signed
    # decimals in the latter are numeric cells, not arbitrary spreadsheet formulas.
    for row in rows:
        for index, cell in enumerate(row):
            if index == 3 and row[1] == "difference":
                Decimal(cell)
            elif cell.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
                raise ValueError("unsafe reviewed CSV cell")
    out = io.StringIO(newline="")
    csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
    return out.getvalue()


# Reuse the exact CSV validation and precision contract rather than independently
# calculating the same deltas for a human-readable report.
LABELS = (
    "Общие словоформы", "Только в первой книге", "Только во второй книге",
    "Формы с ≥5 употреблениями в паре", "Исключённые редкие формы",
    "Сбалансированные формы", "Доминируют в первой книге",
    "Доминируют во второй книге", "Общие формы / объединение",
    "Перекрытие частот", "Расхождение Йенсена — Шеннона",
    "Доля доминирующих словоупотреблений в первой книге",
    "Доля доминирующих словоупотреблений во второй книге",
)


def render_reviewed_pairs_markdown(grin: bytes, cross: bytes) -> str:
    """Render only validated, immutable public aggregate projections."""
    rows = list(csv.DictReader(io.StringIO(render_reviewed_pairs_csv(grin, cross))))
    values = {(r["pair"], r["section"], r["field"]): r["value"] for r in rows}

    def value(pair, section, field):
        return values[(pair, section, field)]

    lines = [
        "# Scriptorium · две лексические пары", "",
        "**DIAGNOSTIC_ONLY · M2: 0/5 · корпус NOT_VERIFIED.**",
        "Воспроизведение сохранённых измерений, не новый анализ книг.",
        "Грин: «Дорога в никуда» / «Бегущая по волнам». "
        "Белый / Толстой: «Серебряный голубь» / «Гиперболоид инженера Гарина».",
        "Словоформы NFC + casefold, без лемматизации и слияния ё/е.",
        "Две пары не позволяют определить авторство или эффект жанра; "
        "это не оценка качества и не совпадение с ФантЛабом.", "",
        "| Показатель | Единица | Грин × Грин | Белый × Толстой | Разница (вторая − первая) |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for field, label in zip(AGGREGATES, LABELS, strict=True):
        unit = ("бит" if field.endswith("_bits") else "%" if field.endswith("_percent")
                else "словоформы")
        if field in DIFFERENCES:
            delta = value("cross_minus_grin", "difference", field)
            if Decimal(delta) > 0:
                delta = "+" + delta
            delta += " бит" if unit == "бит" else " п. п."
        else:
            delta = "—"
        lines.append(f'| {label} | {unit} | {value("grin", "aggregate", field)} | '
                     f'{value("cross", "aggregate", field)} | {delta} |')
    lines.extend(["", "NOT_RETAINED — значение не сохранено, не ноль. "
                  "Точность исходных протоколов сохранена; разность JSD округлена до 4 знаков.",
                  "", "## Издания и источники", ""])
    for pair in ("grin", "cross"):
        for side in ("left", "right"):
            lines.extend([
                f'- {value(pair, side, "author")} · {value(pair, side, "title")}',
                f'  - Edition: `{value(pair, side, "edition_id")}`',
                f'  - Normalized SHA-256: `{value(pair, side, "normalized_sha256")}`',
                f'  - Символов с пробелами: {value(pair, side, "characters_including_spaces")}; '
                f'слов: {value(pair, side, "word_tokens")}',
            ])
        lines.extend([
            f'- Протокол {pair}: SHA-256 `{value(pair, "report", "projection_sha256")}`',
            f'  - CI: https://github.com/drevendev/Scriptorium/actions/runs/'
            f'{value(pair, "provenance", "ci_run_id")}',
        ])
    lines.extend(["", "Только агрегаты; исходный текст, отдельные формы и их хеши не включены.",
                  "Идентичность входа ФантЛаба UNKNOWN. Публикация новых текстов не разрешена этим отчётом.", ""])
    return "\n".join(lines)


def render_reviewed_pairs_html(grin: bytes, cross: bytes) -> str:
    """Standalone, source-free report; all values use the exact CSV replay."""
    rows = list(csv.DictReader(io.StringIO(render_reviewed_pairs_csv(grin, cross))))
    values = {(r["pair"], r["section"], r["field"]): r["value"] for r in rows}

    def value(pair, section, field):
        return escape(values[(pair, section, field)], quote=True)

    def difference(field):
        raw = values[("cross_minus_grin", "difference", field)]
        sign = "+" if Decimal(raw) > 0 else ""
        unit = "бит" if field.endswith("_bits") else "п. п."
        return f"{sign}{escape(raw)} {unit}"

    pair_labels = {"grin": "Грин × Грин", "cross": "Белый × Толстой"}
    parts = ['''<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium · Две лексические пары</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f6f2e9;color:#262b2c;font:1rem/1.55 system-ui,sans-serif}
main{max-width:72rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}
h1{font-size:clamp(2rem,5vw,3rem);margin:.4em 0}
h2{margin-top:2rem} h3{margin:.2em 0 .8em}
.eyebrow{font-size:.85rem;letter-spacing:.08em;text-transform:uppercase}
.note{border-left:4px solid #95662d;padding:.5rem 1rem;background:#fffaf0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1rem}
article{background:#fff;border:1px solid #d5cec2;border-radius:.5rem;padding:1rem;min-width:0}
.measure{display:flex;justify-content:space-between;gap:.5rem;flex-wrap:wrap;font-variant-numeric:tabular-nums}
meter{width:100%;height:1.1rem;accent-color:#2b625b}
.delta{font-size:.9rem;color:#3f4b4b}
.scroll{overflow-x:auto;border:1px solid #d5cec2;border-radius:.4rem;background:#fff}
table{border-collapse:collapse;width:100%;min-width:44rem;font-variant-numeric:tabular-nums}
caption{text-align:left;padding:.8rem;font-weight:bold}
th,td{text-align:right;padding:.65rem;border-bottom:1px solid #e0dbd3}
th:first-child{text-align:left} thead{background:#e8e4da} tbody th{font-weight:500}
td.missing{font-size:.8rem;color:#555}
a{color:#145c67;overflow-wrap:anywhere} code{overflow-wrap:anywhere;word-break:break-word}
:focus-visible{outline:3px solid #145c67;outline-offset:3px}
@media print{body{background:white}main{max-width:none;padding:0}.scroll{overflow:visible}
table{min-width:0;font-size:9pt} th,td{padding:3pt;overflow-wrap:anywhere}
article,tr{break-inside:avoid}.cards{display:block}article{margin:.5rem 0}}
</style></head><body><main>
<p class="eyebrow">Scriptorium · Лексический анализ</p>
<h1>Две лексические пары</h1>
<p>Грин: «Дорога в никуда» / «Бегущая по волнам».<br>
Белый / Толстой: «Серебряный голубь» / «Гиперболоид инженера Гарина».</p>
<div class="note"><strong>DIAGNOSTIC_ONLY · M2: 0/5 · корпус NOT_VERIFIED.</strong>
<p>Воспроизведение сохранённых измерений, не новый анализ книг. Словоформы NFC + casefold,
без лемматизации и слияния ё/е. Две пары не позволяют определить авторство, эффект жанра,
качество произведения или совпадение с ФантЛабом.</p></div>
<h2>Три показателя сравнения</h2>
<p>Шкалы фиксированы: 0–100% для перекрытий; 0–1 бит для расхождения.
Большее расхождение означает более разные наблюдаемые частоты, а не худший текст.</p>
<div class="cards">''']
    for index, field in enumerate(DIFFERENCES):
        label = LABELS[AGGREGATES.index(field)]
        maximum, unit = ("1", "бит") if field.endswith("_bits") else ("100", "%")
        parts.append(f'<article><h3>{escape(label)}</h3>')
        for pair, pair_label in pair_labels.items():
            ident = f"meter-{index}-{pair}"
            v = value(pair, "aggregate", field)
            parts.append(
                f'<div class="measure"><label for="{ident}">{pair_label}</label>'
                f'<strong>{v} {unit}</strong></div>'
                f'<meter id="{ident}" min="0" max="{maximum}" value="{v}">{v} {unit}</meter>'
            )
        parts.append(f'<p class="delta">Разница (вторая − первая): {difference(field)}</p></article>')
    parts.append('''</div><h2 id="exact-title">Все измерения</h2>
<p id="scroll-note">На узком экране таблицу можно прокручивать горизонтально.
NOT_RETAINED — значение не сохранено, не ноль.</p>
<div class="scroll" tabindex="0" role="region" aria-labelledby="exact-title" aria-describedby="scroll-note">
<table><caption>13 агрегатных показателей, точность исходных протоколов</caption>
<thead><tr><th scope="col">Показатель</th><th scope="col">Единица</th>
<th scope="col">Грин × Грин</th><th scope="col">Белый × Толстой</th>
<th scope="col">Разница</th></tr></thead><tbody>''')
    for field, label in zip(AGGREGATES, LABELS, strict=True):
        unit = ("бит" if field.endswith("_bits") else "%" if field.endswith("_percent") else "словоформы")
        parts.append(f'<tr><th scope="row">{escape(label)}</th><td>{unit}</td>')
        for pair in pair_labels:
            v = value(pair, "aggregate", field)
            cls = ' class="missing"' if v == "NOT_RETAINED" else ""
            parts.append(f'<td{cls} data-export-pair="{pair}" data-export-field="{field}" data-exact="{v}">{v}</td>')
        if field in DIFFERENCES:
            raw = value("cross_minus_grin", "difference", field)
            parts.append(f'<td data-export-pair="cross_minus_grin" data-export-field="{field}" data-exact="{raw}">{difference(field)}</td>')
        else:
            parts.append("<td>—</td>")
        parts.append("</tr>")
    parts.append('''</tbody></table></div>
<p>Разность JSD округлена до 4 знаков. Разности процентов выражены в процентных пунктах.</p>
<h2>Издания и источники</h2><div class="cards">''')
    for pair, label in pair_labels.items():
        parts.append(f"<article><h3>{label}</h3>")
        for side in ("left", "right"):
            parts.append(f'<p><strong>{value(pair, side, "author")} · {value(pair, side, "title")}</strong><br>'
                         f'Издание: <code>{value(pair, side, "edition_id")}</code><br>'
                         f'Нормализованный SHA-256: <code>{value(pair, side, "normalized_sha256")}</code><br>'
                         f'Символов с пробелами: {value(pair, side, "characters_including_spaces")}; '
                         f'слов: {value(pair, side, "word_tokens")}</p>')
        parts.append(f'<p>SHA-256 протокола: <code>{value(pair, "report", "projection_sha256")}</code><br>'
                     f'<a href="https://github.com/drevendev/Scriptorium/actions/runs/{value(pair, "provenance", "ci_run_id")}">CI — доказательства</a></p></article>')
    parts.append('''</div><p>Только агрегаты; исходный текст, отдельные формы и их хеши не включены.
Идентичность входа ФантЛаба UNKNOWN. Публикация новых текстов не разрешена этим отчётом.</p>
</main></body></html>''')
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grin", type=Path, nargs="?")
    parser.add_argument("cross", type=Path, nargs="?")
    parser.add_argument("--root", type=Path, help="checkout containing the two reviewed assets")
    parser.add_argument("--format", choices=("csv", "markdown", "html"), default="csv")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path)
    mode.add_argument("--check", type=Path)
    args = parser.parse_args(argv)
    if args.root is not None:
        if args.grin is not None or args.cross is not None:
            parser.error("--root cannot be combined with explicit projection paths")
        args.grin = args.root / "assets/grin-lexical-diagnostic.json"
        args.cross = args.root / "assets/bely-tolstoy-lexical-diagnostic.json"
    elif args.grin is None or args.cross is None:
        parser.error("provide both projection paths or --root")
    try:
        renderer = {"csv": render_reviewed_pairs_csv, "markdown": render_reviewed_pairs_markdown,
                    "html": render_reviewed_pairs_html}[args.format]
        result = renderer(
            _read_bounded_regular_file(args.grin, MAX_BYTES, "Grin projection"),
            _read_bounded_regular_file(args.cross, MAX_BYTES, "cross-author projection"))
        if args.check is not None:
            if _read_bounded_regular_file(args.check, MAX_BYTES, "reviewed report") != result.encode("utf-8"):
                parser.error("reviewed pairs report bytes differ")
        elif args.output is not None:
            _write_new(args.output, result)
        else:
            print(result, end="")
    except FileExistsError:
        parser.error("report output already exists; choose another destination")
    except (OSError, LocalInputError, ValueError):
        parser.error("unable to replay exact reviewed lexical projections")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
