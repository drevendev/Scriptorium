"""Compare any two editions in the pinned, source-free installed Reader snapshot."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_CEILING, localcontext
from html import escape
from importlib.resources import files
import json
from pathlib import Path

from .analyze import _write_new
from .metric_catalog import build_catalog
from .reader_snapshot import git_blob, packaged_expanded_snapshot
from .measured_pair_csv import render_csv
from .reader_profile_snapshot import correct_snapshot
from .reader_current_snapshot import packaged_anna_receipt, read_anna_receipt, refresh_anna_snapshot
from .csv_safety import write_csv_stdout

SCHEMA = "scriptorium-measured-pair-v1"
CURRENT_SCHEMA = "scriptorium-measured-pair-v3"
SNAPSHOT_BLOB = "a84986fd72ad616006b8ce179d1653e5ecf13729"
EXPANDED_SNAPSHOT_BLOB = "4ff1e99393af186764cf8927c64e2a9ecbb04196"
DELTA_UNITS = {
    "percent": "percentage points",
    "characters/word": "characters/word",
    "characters/sentence": "characters/sentence",
    "occurrences/1000_words": "occurrences/1000_words",
}
PROFILES = {
    "metrics": "scriptorium-metrics-v4",
    "normalization": "scriptorium-text-v1",
    "dialogue": "scriptorium-dialogue-v1",
    "vocabulary": "scriptorium-vocabulary-v1",
    "punctuation": "scriptorium-punctuation-v2",
}
BOUNDARY = "DIAGNOSTIC_ONLY; FantLab input UNKNOWN; M2 0/5"


def packaged_snapshot() -> bytes:
    return files("scriptorium").joinpath("data", "evidence-snapshot.json").read_bytes()


def _books(raw: bytes) -> dict:
    digest = git_blob(raw)
    if digest not in (SNAPSHOT_BLOB, EXPANDED_SNAPSHOT_BLOB):
        raise ValueError("installed measured snapshot digest mismatch")
    snapshot = json.loads(raw, parse_float=Decimal)
    if (snapshot["schema"] != "scriptorium-ru-reader-v2"
            or snapshot["scientific_claim"] != "DIAGNOSTIC_ONLY"
            or snapshot["fantlab_input_identity"] != "UNKNOWN"
            or snapshot["counts"]["m2_source_matched"] != 0):
        raise ValueError("unsupported snapshot evidence")
    books = {b["key"]: b for b in snapshot["books"] if b["text_status"] == "measured"}
    if len(books) != 11 or any(b["language"] != "ru" or b["profiles"] != PROFILES
                              for b in books.values()):
        raise ValueError("measured edition/profile mismatch")
    return books


def _identity(book: dict) -> dict:
    return {key: book[key] for key in (
        "key", "candidate_id", "display_title", "display_author", "family_id",
        "edition_id", "original_language", "language", "translator",
        "source_sha256", "blob_sha1", "evidence_url",
    )}


def _observation(row: dict | None) -> tuple[str, str | None]:
    if row is None:
        return "ABSENT", None
    if row["actual"] is None:
        if row["status"] not in ("not_run", "unavailable"):
            raise ValueError("invalid missing measurement")
        return row["status"].upper(), None
    v = row["actual"]
    if row["status"] != "measured" or type(v) not in (int, Decimal):
        raise ValueError("invalid measured value")
    v = Decimal(v)
    if not v.is_finite() or v < 0:
        raise ValueError("invalid measured value")
    return "MEASURED", format(v, "f")


def build_comparison(raw: bytes, left_key: str, right_key: str) -> dict:
    """Return exact decimal strings; no source text or inferred missing values."""
    return _build_comparison(raw, _books(raw), left_key, right_key)


def _build_comparison(raw: bytes, books: dict, left_key: str, right_key: str) -> dict:
    if left_key == right_key or left_key not in books or right_key not in books:
        raise ValueError("select two different measured keys; see --list")
    left, right = books[left_key], books[right_key]
    catalog = build_catalog(language="ru")
    rows = []
    left_rows = {row["id"]: row for row in left["metrics"]}
    right_rows = {row["id"]: row for row in right["metrics"]}
    for definition in catalog["metrics"]:
        key, unit = definition["id"], definition["unit"]
        ls, lv = _observation(left_rows.get(key))
        rs, rv = _observation(right_rows.get(key))
        delta_unit = DELTA_UNITS.get(unit)
        delta = None
        if lv is not None and rv is not None and delta_unit is not None:
            with localcontext() as ctx:
                ctx.prec = 80
                delta = format(Decimal(rv) - Decimal(lv), "f")
        rows.append({
            **definition, "left_status": ls, "left_value": lv,
            "right_status": rs, "right_value": rv,
            "delta_right_minus_left": delta, "delta_unit": delta_unit,
        })
    return {
        "schema": SCHEMA, "snapshot_git_blob_sha1": git_blob(raw),
        "metric_contract_id": catalog["metric_contract_id"],
        "profiles": dict(PROFILES), "scientific_boundary": BOUNDARY,
        "value_encoding": "exact decimal strings from retained JSON; null means missing",
        "source_text_included": False, "left": _identity(left), "right": _identity(right),
        "rows": rows,
    }


def build_profile_comparison(raw: bytes, left_key: str, right_key: str) -> dict:
    """Version 2 JSON with per-edition profiles and conservative mixed-profile deltas."""
    corrected = correct_snapshot(raw)
    report = build_comparison(raw, left_key, right_key)
    snapshot = json.loads(corrected, parse_float=Decimal)
    books = {book["key"]: book for book in snapshot["books"]}
    report["schema"] = "scriptorium-measured-pair-v2"
    report["source_snapshot_git_blob_sha1"] = git_blob(raw)
    report["snapshot_git_blob_sha1"] = git_blob(corrected)
    report["profile_correction_evidence_url"] = snapshot["profile_correction_evidence_url"]
    del report["profiles"]
    for side in ("left", "right"):
        report[side]["profiles"] = books[report[side]["key"]]["profiles"]
    same = report["left"]["profiles"] == report["right"]["profiles"]
    report["profile_relation"] = "SAME_PROFILE" if same else "MIXED_PROFILE"
    report["delta_policy"] = "same complete profile only; descriptive, not parity"
    if not same:
        for row in report["rows"]:
            row["delta_right_minus_left"] = None
    return report


def build_current_comparison(raw: bytes, left_key: str, right_key: str, receipt: bytes) -> dict:
    """Compare the reviewed current snapshot, without modifying either historical mode."""
    _books(raw)
    refreshed = refresh_anna_snapshot(raw, receipt)
    snapshot = json.loads(refreshed, parse_float=Decimal)
    books = {b["key"]: b for b in snapshot["books"] if b["text_status"] == "measured"}
    if len(books) != 11 or any(b["profiles"] != PROFILES for b in books.values()):
        raise ValueError("current measured profile mismatch")
    report = _build_comparison(refreshed, books, left_key, right_key)
    report["schema"] = CURRENT_SCHEMA
    report["source_snapshot_git_blob_sha1"] = git_blob(raw)
    for key in ("profile_correction_evidence_url", "anna_current_receipt_git_blob_sha1",
                "anna_current_receipt_url"):
        report[key] = snapshot[key]
    del report["profiles"]
    for side in ("left", "right"):
        report[side]["profiles"] = books[report[side]["key"]]["profiles"]
    report["profile_relation"] = "SAME_PROFILE"
    report["delta_policy"] = "same complete profile only; descriptive, not parity"
    return report


def _availability_summary(report: dict) -> str:
    """Describe numeric coverage, not comparability or scientific confidence."""
    both = left_only = right_only = neither = deltas = 0
    for row in report["rows"]:
        left = row["left_value"] is not None
        right = row["right_value"] is not None
        if left and right:
            both += 1
        elif left:
            left_only += 1
        elif right:
            right_only += 1
        else:
            neither += 1
        deltas += row["delta_right_minus_left"] is not None
    return (f"Из {len(report['rows'])} показателей: в обоих изданиях — {both}; "
            f"только в левом — {left_only}; только в правом — {right_only}; "
            f"ни в одном — {neither}. Числовых разностей — {deltas}.")


def render_markdown(report: dict) -> str:
    corrected = report["schema"] in ("scriptorium-measured-pair-v2", CURRENT_SCHEMA)
    lines = ["# Scriptorium — сравнение измеренных изданий", "",
             "Описательные измерения, не рейтинг качества, не эффект автора или переводчика.",
             "Исходный текст FantLab неизвестен; M2: 0/5.", "",
             "Разность = правое минус левое. Доли — в процентных пунктах. "
             "Абсолютные количества показаны без разности.", ""]
    if corrected:
        relation = report["profile_relation"]
        lines += [f"**{relation}** — " +
                  ("Разные версии алгоритмов. Числа сохранены; разности отключены."
                   if relation == "MIXED_PROFILE" else
                   "Версии алгоритмов совпадают; разности описательные, не доказательство паритета."),
                  f"[Основание исправления профиля]({report['profile_correction_evidence_url']})", ""]
    if report["schema"] == CURRENT_SCHEMA:
        lines += ["Актуальный снимок: повторный анализ Анны Карениной.",
                  f"[Источник актуального измерения]({report['anna_current_receipt_url']})",
                  f"Git blob: `{report['anna_current_receipt_git_blob_sha1']}`.", ""]
    for side, label in (("left", "Левое"), ("right", "Правое")):
        b = report[side]
        translator = b["translator"]
        name = translator["name"] if translator is not None else "оригинал"
        lines += [f"**{label}: {b['display_author']} — {b['display_title']}** ({name})",
                  f"- Издание: `{b['edition_id']}`; SHA-256: `{b['source_sha256']}`.",
                  f"- [Источник измерений]({b['evidence_url']})", ""]
        if corrected:
            lines += ["Версии профиля: " + "; ".join(
                f"{k}: `{v}`" for k, v in b["profiles"].items()) + ".", ""]
    if corrected:
        lines += [f"Формат: `{report['schema']}`; контракт: `{report['metric_contract_id']}`.",
                  f"Исходный снимок: `{report['source_snapshot_git_blob_sha1']}`.", ""]
    lines += [f"Снимок: `{report['snapshot_git_blob_sha1']}`.", "",
              _availability_summary(report), "",
              "| Показатель | Единица | Левое | Правое | Разность (единица) |",
              "| --- | --- | ---: | ---: | ---: |"]
    for row in report["rows"]:
        lv = row["left_value"] if row["left_value"] is not None else row["left_status"]
        rv = row["right_value"] if row["right_value"] is not None else row["right_status"]
        delta = row["delta_right_minus_left"]
        d = "—" if delta is None else f"{'+' if Decimal(delta) > 0 else ''}{delta} ({row['delta_unit']})"
        lines.append(f"| {row['label']} | {row['unit']} | {lv} | {rv} | {d} |")
    lines += ["", "ABSENT — нет записи; NOT_RUN — не выполнено; UNAVAILABLE — недоступно. "
              "Ни одно из них не является нулём."]
    return "\n".join(lines) + "\n"



# Fixed metric choices; charts are descriptive and share a zero-based scale
# within each pair. The exact table is the authoritative value representation.
CHART_FIELDS = (
    "fantlab.general.mean_word_length_chars",
    "fantlab.general.mean_sentence_length_chars",
    "fantlab.dialogue.share_percent",
)
CHART_UNITS = {
    "characters/word": "симв./слово",
    "characters/sentence": "симв./предл.",
    "percent": "%",
}


def render_html(report: dict) -> str:
    """Standalone HTML from the same validated report as JSON and Markdown."""
    corrected = report["schema"] in ("scriptorium-measured-pair-v2", CURRENT_SCHEMA)
    mixed = corrected and report["profile_relation"] == "MIXED_PROFILE"

    def e(value):
        return escape(str(value), quote=True)

    def shown(row, side):
        value = row[side + "_value"]
        return value if value is not None else row[side + "_status"]

    def delta_text(row):
        value = row["delta_right_minus_left"]
        if value is None:
            return "—"
        return ("+" if Decimal(value) > 0 else "") + value + " (" + row["delta_unit"] + ")"

    parts = ['''<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scriptorium · Сравнение изданий</title>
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
td,th{overflow-wrap:anywhere;vertical-align:top}
.measure label,.measure strong{overflow-wrap:anywhere;min-width:0}
small{display:block;color:#465251}
@media print{table{table-layout:fixed}thead{display:table-header-group}}
</style></head><body><main>
<p class="eyebrow">Scriptorium · Измеренные произведения</p>
<h1>Сравнение двух изданий</h1>
<div class="note" id="scientific-boundary"><strong>DIAGNOSTIC_ONLY · M2: 0/5 · FantLab input UNKNOWN</strong>
<p>Сохранённые описательные измерения, не новый анализ книг. Различия изданий,
переводов и содержания не позволяют судить об авторстве, качестве или эффекте переводчика.</p></div>
<h2>Выбранные издания</h2><div class="cards">''']
    for side, label in (("left", "Левое"), ("right", "Правое")):
        b = report[side]
        translator = b["translator"]
        name = "Оригинал" if translator is None else "Перевод: " + translator["name"]
        parts.append(f'<article><small>{label}</small><h3>{e(b["display_title"])}</h3>'
                     f'<p>{e(b["display_author"])} · {e(name)}</p>')
        if corrected:
            parts.append('<p>Версии профиля:</p><ul>' + "".join(
                f'<li>{e(k)}: <code>{e(v)}</code></li>' for k, v in b["profiles"].items()
            ) + '</ul>')
        parts[-1] += '</article>'
    if corrected:
        parts.append('</div><div class="note" id="profile-relation"><strong>' +
                     e(report["profile_relation"]) + '</strong><p>' +
                     ('Разные версии алгоритмов. Числа сохранены, но разности и общие графики отключены.'
                      if mixed else 'Версии алгоритмов совпадают; разности описательные, не доказательство паритета.') +
                     '</p><p><a href="' + e(report["profile_correction_evidence_url"]) +
                     '">Основание исправления профиля</a></p></div><div>')
    if report["schema"] == CURRENT_SCHEMA:
        parts.append('<p id="current-anna-evidence">Актуальный снимок: повторный анализ Анны Карениной. '
                     '<a href="' + e(report["anna_current_receipt_url"]) +
                     '">Источник актуального измерения</a> · Git blob: <code>' +
                     e(report["anna_current_receipt_git_blob_sha1"]) + '</code>.</p>')
    if mixed:
        parts.append('</div><h2>Графики не построены</h2><p>См. отдельные измерения в таблице ниже.</p><div>')
    else:
        parts.append('''</div><h2>Три показателя стиля</h2>
<p>Обе книги на общей шкале от нуля: 0–100% для доли диалогов,
для длин — округлённый вверх максимум этой пары (не предел метрики).
Шкалы длин могут отличаться между парами. Это не рейтинг.</p>
<div class="cards">''')
    rows = {r["id"]: r for r in report["rows"]}
    for index, field in enumerate(() if mixed else CHART_FIELDS):
        row = rows[field]
        unit = CHART_UNITS[row["unit"]]
        values = [Decimal(row[s + "_value"]) for s in ("left", "right")
                  if row[s + "_value"] is not None]
        maximum = Decimal(100) if row["unit"] == "percent" else max(
            [Decimal(1)] + [v.to_integral_value(rounding=ROUND_CEILING) for v in values])
        if any(v < 0 or v > maximum for v in values):
            raise ValueError("chart observation outside scale")
        upper = format(maximum, "f")
        parts.append(f'<article><h3>{e(row["label"])}</h3><small>Шкала: 0–{upper} {e(unit)}</small>')
        for side, label in (("left", "Левое"), ("right", "Правое")):
            ident = f"meter-{index}-{side}"
            value = row[side + "_value"]
            if value is None:
                parts.append(f'<p>{label}: {e(shown(row, side))}</p>')
                continue
            book = report[side]
            translator = book["translator"]
            edition_label = ("оригинал" if translator is None else "перевод: " + translator["name"])
            caption = f'{label}: {book["display_title"]} ({edition_label})'
            accessible_name = f'{row["label"]} — {caption}'
            parts.append(f'<div class="measure"><label for="{ident}">{e(caption)}</label>'
                         f'<strong>{e(value)} {e(unit)}</strong></div>'
                         f'<meter id="{ident}" data-field="{e(field)}" data-side="{side}" '
                         f'aria-label="{e(accessible_name)}" aria-valuetext="{e(value)} {e(unit)}" '
                         f'min="0" max="{upper}" value="{e(value)}">{e(value)} {e(unit)}</meter>')
        parts.append(f'<p class="delta">Правое − левое: {e(delta_text(row))}</p></article>')
    parts.append('''</div><h2 id="exact-title">Все измерения</h2>
<p class="note" id="metric-availability">''' + e(_availability_summary(report)) + '''</p>
<p id="scroll-note">На узком экране таблицу можно прокручивать горизонтально.
ABSENT — нет записи; NOT_RUN — не выполнено; UNAVAILABLE — недоступно.
Ни одно из них не является нулём. Разности долей — в процентных пунктах;
абсолютные количества показаны без разности.</p>
<div class="scroll" tabindex="0" role="region" aria-labelledby="exact-title" aria-describedby="scroll-note">
<table><caption>29 зарегистрированных показателей, точные десятичные значения</caption>
<thead><tr><th scope="col">Показатель</th><th scope="col">Единица</th>
<th scope="col">Левое</th><th scope="col">Правое</th>
<th scope="col">Разность</th></tr></thead><tbody>''')
    for row in report["rows"]:
        field = e(row["id"])
        parts.append(f'<tr data-field="{field}"><th scope="row">{e(row["label"])}'
                     f'<small>{e(row["compatibility_status"])} · {e(row["definition_evidence"])}</small></th>'
                     f'<td>{e(row["unit"])}</td>')
        for side in ("left", "right"):
            status = row[side + "_status"]
            value = shown(row, side)
            cls = ' class="missing"' if status != "MEASURED" else ""
            parts.append(f'<td{cls} data-side="{side}" data-status="{e(status)}" '
                         f'data-exact="{e(value)}">{e(value)}</td>')
        value = row["delta_right_minus_left"]
        exact = "—" if value is None else value
        parts.append(f'<td data-side="delta" data-exact="{e(exact)}">{e(delta_text(row))}</td></tr>')
    parts.append('''</tbody></table></div>
<h2>Происхождение данных</h2><div class="cards">''')
    for side, label in (("left", "Левое"), ("right", "Правое")):
        b = report[side]
        parts.append(f'<article><h3>{label}: {e(b["display_title"])}</h3>'
                     f'<p>Издание: <code>{e(b["edition_id"])}</code><br>'
                     f'Язык оригинала: {e(b["original_language"])}; измеренный: {e(b["language"])}<br>'
                     f'SHA-256: <code>{e(b["source_sha256"])}</code><br>'
                     f'Git blob SHA-1: <code>{e(b["blob_sha1"])}</code></p>'
                     f'<p><a href="{e(b["evidence_url"])}">Источник измерений</a></p></article>')
    parts.append(f'</div><p>Снимок: <code>{e(report["snapshot_git_blob_sha1"])}</code> · '
                 f'Контракт: <code>{e(report["metric_contract_id"])}</code>.</p>')
    if corrected:
        parts.append('<p>Формат: <code>' + e(report["schema"]) +
                     '</code> · Исходный снимок: <code>' +
                     e(report["source_snapshot_git_blob_sha1"]) + '</code>.</p>')
    else:
        parts.append('<p>Версии: ' + "; ".join(f'{e(k)}: <code>{e(v)}</code>'
                     for k, v in report["profiles"].items()) + '.</p>')
    parts.append('<p>Только агрегаты; исходный текст не включён. '
                 'Inferred — предположительная реализация; extension — расширение Scriptorium.</p>'
                 '</main></body></html>')
    return "\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare two installed measured Russian editions offline.")
    parser.add_argument("left", nargs="?")
    parser.add_argument("right", nargs="?")
    parser.add_argument("--expanded-beketova", action="store_true",
                        help="use the reviewed 24-field Beketova evidence; default keeps historical snapshot")
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--corrected-profiles", action="store_true",
                          help="version 2 JSON, HTML, Markdown or CSV with corrected profiles; mixed-profile deltas omitted")
    profiles.add_argument("--current-anna-receipt", type=Path,
                          help="version 3 report from exact reviewed current-profile Anna JSON (#817)")
    profiles.add_argument("--bundled-current", action="store_true",
                          help="version 3 report using the installed exact #817 receipt; no download")
    parser.add_argument("--list", action="store_true", help="list measured edition keys")
    parser.add_argument("--format", choices=("markdown", "json", "html", "csv"), default="markdown")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path)
    mode.add_argument("--check", type=Path, help="verify a saved pair report byte-for-byte; never modify")
    args = parser.parse_args(argv)
    if args.check is not None and args.list:
        parser.error("--check requires a pair, not --list")
    if args.corrected_profiles and args.list:
        parser.error("--corrected-profiles requires a pair")
    if (args.current_anna_receipt or args.bundled_current) and args.list:
        parser.error("current profile mode requires a pair, not --list")
    try:
        raw = packaged_expanded_snapshot() if args.expanded_beketova else packaged_snapshot()
        if args.list:
            if args.left is not None or args.right is not None:
                parser.error("--list cannot be combined with edition keys")
            if args.format not in ("markdown", "json"):
                parser.error("--list supports markdown or json")
            catalog = [_identity(b) for b in _books(raw).values()]
            rendered = (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n"
                        if args.format == "json" else
                        "\n".join(f"{b['key']} — {b['display_title']} · {b['display_author']}"
                                  for b in catalog) + "\n")
        else:
            builder = build_profile_comparison if args.corrected_profiles else build_comparison
            receipt = (packaged_anna_receipt() if args.bundled_current else
                       read_anna_receipt(args.current_anna_receipt) if args.current_anna_receipt else None)
            report = (build_current_comparison(raw, args.left, args.right, receipt)
                      if receipt is not None else builder(raw, args.left, args.right))
            rendered = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                        if args.format == "json" else
                        render_html(report) if args.format == "html" else
                        render_csv(report) if args.format == "csv" else render_markdown(report))
        if args.check is not None:
            expected = rendered.encode("utf-8")
            with args.check.open("rb") as candidate:
                matches = candidate.read(len(expected) + 1) == expected
            if not matches:
                parser.error("report differs from the exact measured-pair replay")
        elif args.output is None:
            if args.format == "csv":
                write_csv_stdout(rendered)
            else:
                print(rendered, end="")
        else:
            _write_new(args.output, rendered)
    except FileExistsError:
        parser.error("output already exists")
    except (OSError, ValueError):
        parser.error("unable to compare pinned editions; see --list and choose a new output")
    return 0
