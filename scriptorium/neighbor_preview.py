"""Static, source-free summary of corrected metric neighbors for branch Pages."""
import json
from html import escape
from urllib.parse import urlencode

from scriptorium.measured_neighbors import build_report, _decimal
from scriptorium.neighbor_pool_sensitivity import add_pool_sensitivity
from scriptorium.reader_snapshot import LEGACY_BLOB, git_blob

START = '<!-- BEGIN corrected-neighbor-preview -->'
END = '<!-- END corrected-neighbor-preview -->'
CURRENT_START = '<!-- BEGIN current-neighbor-preview -->'
CURRENT_END = '<!-- END current-neighbor-preview -->'


def render_preview(raw: bytes, *, anna_receipt: bytes | None = None) -> str:
    if git_blob(raw) != LEGACY_BLOB:
        raise ValueError('expected the exact historical Reader snapshot')
    keys = [b['key'] for b in json.loads(raw)['books'] if b['text_status'] == 'measured']
    current = anna_receipt is not None
    reports = [build_report(raw, key, sensitivity=True, anna_receipt=anna_receipt,
                            all_peers=current) for key in keys]
    if current and any(r['status'] != 'RANKED' or len(r['pool_keys']) != 11
                       or len(r['neighbors']) != 10
                       or r['sensitivity']['status'] != 'COMPLETE' for r in reports):
        raise ValueError('unexpected current ranking coverage')
    lines = [START, '<details class="complete-pair neighbor-v2" id="corrected-neighbor-preview">',
             '<summary>Похожие книги v2 · исправленные профили · 11 редакций</summary>',
             '<p>По трём показателям: доля диалогов (%), средняя длина предложения (символов / предложение), запятые на 1000 слов. Меньшее безразмерное расстояние означает большее сходство только по этим показателям. Сравниваются полные наборы измерений с одинаковыми профилями; каждый показатель нормирован по диапазону совместимых книг. Это не жанр, сюжет, авторство или оценка качества.</p>',
             '<p>Устойчивость: сохраняются ли первое место и состав тройки при исключении любого одного из трёх показателей. Это проверка выбора метрик, а не статистическая уверенность. 10 редакций имеют рейтинг; у одной нет совместимых соседей. Исторический снимок (298 полей), без расширения Бекетовой. M2: 0/5 · DIAGNOSTIC_ONLY.</p>',
             '<div class="pair-editions neighbor-v2-grid">']
    if current:
        lines[0] = CURRENT_START
        lines[1] = '<details class="complete-pair neighbor-v2" id="current-neighbor-preview">'
        lines[2] = '<summary>Похожие книги v4 · актуальная «Анна Каренина» · 11 редакций</summary>'
        lines[4] = '<p>Устойчивость: сохраняются ли первое место и состав тройки при исключении любого одного из трёх показателей. Это проверка выбора метрик, а не статистическая уверенность. Все 11 редакций имеют рейтинг: по 10 соседей. Сначала показаны три ближайших; остальные семь можно раскрыть. Повторный анализ «Анны Карениной» на metrics-v4 / punctuation-v2; остальные измерения прежние. Снимок из 298 полей, без расширения Бекетовой. M2: 0/5 · DIAGNOSTIC_ONLY.</p>'
    if current:
        lines.insert(5, "<p>Название соседа открывает актуальное сравнение v3 (29 определений, включая расширенные измерения Бекетовой). Сам рейтинг рассчитан на указанном выше снимке без расширения.</p>")
    if current:
        lines.insert(6, '<p>Проверка состава каталога: исключаем по одной из 10 других редакций и пересчитываем диапазоны тех же трёх метрик. Сравниваем с прежним рейтингом оставшихся редакций. Смена лидера учитывается только в проверках, где прежний лидер остаётся и рейтинг вычислим; максимальный сдвиг — по всем вычислимым проверкам, включая исключение лидера. Это не статистическая уверенность.</p>')
    for r in reports:
        a = r['anchor']
        def title(book):
            name = book['display_title'] + ' — ' + book['display_author']
            if book['translator']:
                name += ' · пер. ' + book['translator']['name']
            return escape(name, quote=True)
        attr = 'data-current-neighbor-anchor' if current else 'data-neighbor-anchor'
        lines.append(f'<section class="pair-edition" {attr}="{escape(a["key"], quote=True)}"><h3>{title(a)}</h3>')
        if r['status'] == 'NO_COMPATIBLE_PEERS':
            lines.append('<p>Нет совместимых редакций: исторические metrics-v3 / punctuation-v1. Устойчивость: NOT_RUN.</p>')
        elif r['status'] == 'RANKED' and r['sensitivity']['status'] == 'COMPLETE':
            lines.append('<ol>')
            for index, item in enumerate(r['neighbors']):
                if current and index == 3:
                    lines.extend(['</ol>', '<details class="neighbor-more">',
                                  '<summary>Ещё 7 редакций · места 4–10</summary>', '<ol start="4">'])
                name = title(item["edition"])
                if current:
                    query = urlencode({"current_left": a["key"], "current_right": item["edition"]["key"]})
                    href = escape("?" + query + "#profile-pair-v3", quote=True)
                    name = f'<a href="{href}">{name}</a>'
                lines.append(f'<li>{name} — <strong>{escape(item["distance"])}</strong></li>')
            lines.append('</ol>')
            if current:
                lines.append('</details>')
            yes = lambda flag: 'да' if flag else 'нет'
            audit = r['sensitivity']
            lines.append('<p>Первое место: ' + yes(audit['baseline_top1_retained_in_all_folds'])
                         + '; состав тройки: ' + yes(audit['baseline_top3_membership_retained_in_all_folds']) + '.</p>')
            if current:
                pool = add_pool_sensitivity(r, _decimal)['pool_sensitivity']
                shift = pool['max_rank_shift']
                lines.append('<p class="neighbor-pool-summary">Состав каталога: смена лидера '
                             + str(pool['winner_preserving_changes']) + ' из '
                             + str(pool['winner_preserving_ranked_folds']) + '; без рейтинга '
                             + str(pool['winner_preserving_unranked_folds']) + '; макс. сдвиг позиции '
                             + (str(shift) if shift is not None else 'NOT_RUN') + '.</p>')
        else:
            raise ValueError('unexpected pinned ranking status')
        lines.append('</section>')
    lines.extend(['</div>', '<p class="control-note">Исходный снимок: <code>' + reports[0]['source_snapshot_git_blob_sha1']
                  + '</code> · исправленный: <code>' + reports[0]['snapshot_git_blob_sha1'] + '</code>. '
                  + '<a href="' + escape(reports[0]['profile_correction_evidence_url'], quote=True)
                  + '">Доказательство исправления профиля ↗</a>. Полный автономный отчёт: <code>scriptorium metric-neighbors waves --sensitivity --format html --output neighbors.html</code>.</p>',
                  '</details>', END])
    if current:
        r = reports[0]
        lines[-3] = ('<p class="control-note">Исходный снимок: <code>' + r['source_snapshot_git_blob_sha1']
                     + '</code> · актуальный v4: <code>' + r['snapshot_git_blob_sha1'] + '</code>. '
                     + '<a href="' + escape(r['anna_current_receipt_url'], quote=True)
                     + '">Проверенный повторный анализ Анны ↗</a> · blob: <code>'
                     + r['anna_current_receipt_git_blob_sha1'] + '</code>. '
                     + '<a href="#corrected-neighbor-preview">Исторический рейтинг v2 сохранён ниже</a>. '
                     + 'Другие сравнения и фильтры Reader остаются историческими.</p>')
        lines[-1] = CURRENT_END
    return '\n'.join(lines) + '\n'
