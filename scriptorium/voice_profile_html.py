"""Offline HTML for the exact current-profile descriptive author preview."""
from html import escape
from typing import Mapping

from .voice_profile import CURRENT_VERSION, FEATURES


def render_current_html(artifact: Mapping[str, object]) -> str:
    """Render a freshly built v4 preview; never load source prose or remote assets."""
    boundary = artifact["scientific_boundary"]
    authors = artifact["authors"]
    if (artifact["schema_version"] != CURRENT_VERSION
            or boundary["m3_accepted"] is not False
            or boundary["m2_parity_admissible"] is not False
            or boundary["m2_source_matched"] != 0
            or boundary["cross_validation"] != "NOT_RUN"
            or [a["author_id"] for a in authors] != ["grin", "tolstoy", "dostoevsky"]):
        raise ValueError("current descriptive preview required")
    def esc(value):
        return escape(str(value), quote=True)

    def number(value):
        return f"{value:.6f}"

    names = [esc(a["display_name"]) for a in authors]
    sections = []
    summary = []
    for author in authors:
        works = author["works"]
        metrics = author["metrics"]
        if (len(works) != 2 or [m["id"] for m in metrics] != [f[0] for f in FEATURES]
                or any([o["work_key"] for o in m["per_work"]] != [w["key"] for w in works]
                       for m in metrics)):
            raise ValueError("incomplete current observations")
        title = esc(author["display_name"])
        key = esc(author["author_id"])
        work_list = "".join(
            f'<li><strong>{esc(w["title"])}</strong> — {w["word_weight"]:,} слов. '
            f'<details><summary>Издание и источник</summary><p>{esc(w["edition_id"])}</p>'
            f'<p>SHA-256: <code>{esc(w["source_sha256"])}</code></p>'
            f'<p>{esc(w["evidence_url"])}</p></details></li>' for w in works)
        rows = []
        for m in metrics:
            rows.append(
                f'<tr><th scope="row">{esc(m["label"])}</th><td>{esc(m["unit"])}</td>'
                + "".join(f'<td>{number(o["value"])}</td>' for o in m["per_work"])
                + f'<td>{number(m["weighted_mean"])}</td>'
                + f'<td>{number(m["weighted_population_stddev"])}</td></tr>')
        sections.append(
            f'<section aria-labelledby="{key}"><h2 id="{key}">{title}</h2>'
            f'<p class="meta">2 книги · {author["word_weight_total"]:,} слов</p><ol>{work_list}</ol>'
            f'<div class="table-wrap" tabindex="0" role="region" aria-labelledby="{key}">'
            '<table><caption>Наблюдения по книгам и взвешенные показатели</caption>'
            '<thead><tr><th scope="col">Метрика</th><th scope="col">Единица</th>'
            '<th scope="col">Книга 1</th><th scope="col">Книга 2</th>'
            '<th scope="col">Среднее</th><th scope="col">Разброс</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div></section>')
    for i, (_, label, unit) in enumerate(FEATURES):
        summary.append(f'<tr><th scope="row">{esc(label)}</th><td>{esc(unit)}</td>'
                       + "".join(f'<td>{number(a["metrics"][i]["weighted_mean"])}</td>'
                                 for a in authors) + '</tr>')
    heading = "".join(f'<th scope="col">{name}</th>' for name in names)
    provenance = "".join(
        f'<dt>{label}</dt><dd><code>{esc(artifact[field])}</code></dd>'
        for label, field in (
            ("Исторический снимок", "source_snapshot_git_blob_sha1"),
            ("Актуальный снимок", "current_snapshot_git_blob_sha1"),
            ("Подтверждение #817", "anna_current_receipt_git_blob_sha1"),
        ))
    return """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scriptorium — ритм трёх авторов v4</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f8f5ed;color:#26251f;font:16px/1.6 system-ui,sans-serif}
main{max-width:76rem;margin:auto;padding:clamp(1rem,3vw,2.5rem)}h1,h2{font-family:Georgia,serif;line-height:1.2}
h1{font-size:clamp(2rem,4vw,3rem);margin:.3em 0}h2{font-size:1.6rem;margin:0 0 .4em}
section{background:#fffdf8;border:1px solid #d5ccba;border-radius:.75rem;padding:clamp(.8rem,2vw,1.5rem);margin:1.4rem 0;min-width:0}
.kicker,.meta{color:#594f3e}.notice{border-left:4px solid #786039;padding:.7rem 1rem;background:#f1e9d8}
.table-wrap{overflow-x:auto;max-width:100%;margin-top:1rem}table{border-collapse:collapse;width:100%;font-size:.92rem;font-variant-numeric:tabular-nums}
caption{text-align:left;font-weight:600;margin-bottom:.5rem}th,td{padding:.55rem .65rem;border-bottom:1px solid #ddd5c5;text-align:right}
th:first-child,td:nth-child(2){text-align:left}thead th{background:#eee7d8}tbody tr:nth-child(even){background:#f8f5ed}
td:nth-child(n+3){white-space:nowrap}code,dd,details p,.source-url{overflow-wrap:anywhere}dd{margin:0 0 .75rem}summary{cursor:pointer;min-height:44px}
:focus-visible{outline:3px solid #80541f;outline-offset:3px}li{margin-bottom:.5rem}a{color:#674719}
@media print{body,section{background:white}main{padding:0}section{border:0;padding:0;break-inside:avoid}table{font-size:8pt}th,td{padding:.2rem}.table-wrap{overflow:visible}}
</style></head><body><main>
<header><p class="kicker">Scriptorium · исследовательский предпросмотр v4</p><h1>Ритм трёх авторов</h1>
<p>Шесть измеренных русских оригиналов, восемь сопоставимых показателей на автора. metrics-v4 / punctuation-v2.</p>
<p class="notice"><strong>Не авторский отпечаток.</strong> По две книги на автора; независимая проверка NOT_RUN, M2: 0/5, M3: открыт.
Средние взвешены по словам; разброс — межкнижное стандартное отклонение, не доверительный интервал.
Анна Каренина использует проверенный повторный расчёт #817; исторические результаты сохранены.</p></header>
<section aria-labelledby="compare"><h2 id="compare">Сравнение средних</h2><p>Значения в каждой строке имеют одну единицу; универсального рейтинга нет.</p>
<div class="table-wrap" tabindex="0" role="region" aria-labelledby="compare"><table><caption>Средние, взвешенные по количеству слов</caption>
<thead><tr><th scope="col">Метрика</th><th scope="col">Единица</th>""" + heading + """</tr></thead><tbody>""" + "".join(summary) + """</tbody></table></div></section>
""" + "\n".join(sections) + """
<section aria-labelledby="provenance"><h2 id="provenance">Воспроизводимость</h2><p>Git blob SHA-1 входных и производных данных:</p><dl>""" + provenance + """</dl>
<p class="source-url">Источник подтверждения: """ + esc(artifact["anna_current_receipt_url"]) + """</p>
<p>Отчёт не содержит исходных текстов и не обращается к сети. Только описательное сравнение, не объединённый повторный анализ корпуса.</p></section>
</main></body></html>
"""
