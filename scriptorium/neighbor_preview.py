"""Static, source-free summary of corrected metric neighbors for branch Pages."""
import json
from html import escape

from scriptorium.measured_neighbors import build_report
from scriptorium.reader_snapshot import LEGACY_BLOB, git_blob

START = '<!-- BEGIN corrected-neighbor-preview -->'
END = '<!-- END corrected-neighbor-preview -->'


def render_preview(raw: bytes) -> str:
    if git_blob(raw) != LEGACY_BLOB:
        raise ValueError('expected the exact historical Reader snapshot')
    keys = [b['key'] for b in json.loads(raw)['books'] if b['text_status'] == 'measured']
    reports = [build_report(raw, key, sensitivity=True) for key in keys]
    lines = [START, '<details class="complete-pair neighbor-v2" id="corrected-neighbor-preview">',
             '<summary>Похожие книги v2 · исправленные профили · 11 редакций</summary>',
             '<p>По трём показателям: доля диалогов (%), средняя длина предложения (символов / предложение), запятые на 1000 слов. Меньшее безразмерное расстояние означает большее сходство только по этим показателям. Сравниваются полные наборы измерений с одинаковыми профилями; каждый показатель нормирован по диапазону совместимых книг. Это не жанр, сюжет, авторство или оценка качества.</p>',
             '<p>Устойчивость: сохраняются ли первое место и состав тройки при исключении любого одного из трёх показателей. Это проверка выбора метрик, а не статистическая уверенность. 10 редакций имеют рейтинг; у одной нет совместимых соседей. Исторический снимок (298 полей), без расширения Бекетовой. M2: 0/5 · DIAGNOSTIC_ONLY.</p>',
             '<div class="pair-editions neighbor-v2-grid">']
    for r in reports:
        a = r['anchor']
        def title(book):
            name = book['display_title'] + ' — ' + book['display_author']
            if book['translator']:
                name += ' · пер. ' + book['translator']['name']
            return escape(name, quote=True)
        lines.append(f'<section class="pair-edition" data-neighbor-anchor="{escape(a["key"], quote=True)}"><h3>{title(a)}</h3>')
        if r['status'] == 'NO_COMPATIBLE_PEERS':
            lines.append('<p>Нет совместимых редакций: исторические metrics-v3 / punctuation-v1. Устойчивость: NOT_RUN.</p>')
        elif r['status'] == 'RANKED' and r['sensitivity']['status'] == 'COMPLETE':
            lines.append('<ol>')
            for item in r['neighbors']:
                lines.append(f'<li>{title(item["edition"])} — <strong>{escape(item["distance"])}</strong></li>')
            lines.append('</ol>')
            yes = lambda flag: 'да' if flag else 'нет'
            audit = r['sensitivity']
            lines.append('<p>Первое место: ' + yes(audit['baseline_top1_retained_in_all_folds'])
                         + '; состав тройки: ' + yes(audit['baseline_top3_membership_retained_in_all_folds']) + '.</p>')
        else:
            raise ValueError('unexpected pinned ranking status')
        lines.append('</section>')
    lines.extend(['</div>', '<p class="control-note">Исходный снимок: <code>' + reports[0]['source_snapshot_git_blob_sha1']
                  + '</code> · исправленный: <code>' + reports[0]['snapshot_git_blob_sha1'] + '</code>. '
                  + '<a href="' + escape(reports[0]['profile_correction_evidence_url'], quote=True)
                  + '">Доказательство исправления профиля ↗</a>. Полный автономный отчёт: <code>scriptorium metric-neighbors waves --sensitivity --format html --output neighbors.html</code>.</p>',
                  '</details>', END])
    return '\n'.join(lines) + '\n'
