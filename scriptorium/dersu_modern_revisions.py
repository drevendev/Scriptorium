"""Capture metadata only for the separate modern Dersu Uzala witness (#917)."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from .running_waves_revisions import fetch_page_revisions

TITLE = "Дерсу Узала/Полный текст"
INDEX_REVISION = 5823638
VERSION = "scriptorium-dersu-modern-source-inventory-v1"
# Index revision 5823638: only the thirty chapter links in their printed order.
# Prefaces and appendices are separate routes, never part of this inventory.
CHAPTERS = (
    "I. ОТЪЕЗД",
    "II. СТАРОВЕРЫ И ЗОЛОТОИСКАТЕЛИ",
    "III. ОХОТА ЗА КОЗУЛЯМИ",
    "IV. ПЕРВЫЙ ПОХОД",
    "V. В ГОРАХ",
    "VI. НАВОДНЕНИЕ",
    "VII. ВОЗВРАЩЕНИЕ К МОРЮ",
    "VIII. ЭКСКУРСИЯ НА СЯО-КЕМУ",
    "IX. ТАКЕМА",
    "X. ЛИ-ЦУН-БИН",
    "XI. СТРАШНАЯ НАХОДКА",
    "XII. ОПАСНАЯ ПЕРЕПРАВА",
    "XIII. НА БЕРЕГУ МОРЯ",
    "XIV. КОРЕЙЦЫ-СОБОЛЕВЩИКИ",
    "XV. АМАГИНСКИЕ СТАРОВЕРЫ",
    "XVI. ВОДОПАД",
    "XVII. ТЯЖЕЛЫЙ ПЕРЕХОД",
    "XVIII. НИЗОВЬЯ РЕКИ КУСУНА",
    "XIX. СОЛОНЫ",
    "XX. СЕРДЦЕ ЗАУССУРИЙСКОГО КРАЯ",
    "XXI. ДОЛИНА РЕКИ НАХТОХУ",
    "XXII. ЗАВЕЩАНИЕ",
    "XXIII. ВОЗВРАЩЕНИЕ ХЕЙ БА-ТОУ",
    "XXIV. ЗИМНИЙ ПОХОД",
    "XXV. ЧЕРЕЗ СИХОТЭ-АЛИНЬ",
    "XXVI. ЧЕРТОВА ЮРТА",
    "XXVII. РОЖДЕСТВЕНСКИЕ ПРАЗДНИКИ",
    "XXVIII. НАПАДЕНИЕ ТИГРА",
    "XXIX. КОНЕЦ ПУТЕШЕСТВИЮ",
    "XXX. СМЕРТЬ ДЕРСУ",
)
# Explicit current (not flagged/stable) chapter I, plus observed XV and XXX.
# If any anchor has moved, stop instead of silently adopting a newer witness.
OBSERVED_REVISIONS = {0: INDEX_REVISION, 1: 5835352, 15: 5774038, 30: 5808131}


def expected_pages():
    return ({"ordinal": 0, "title": TITLE},) + tuple(
        {"ordinal": n, "title": f"{TITLE}/{heading}"}
        for n, heading in enumerate(CHAPTERS, 1)
    )


def capture(*, fetcher=fetch_page_revisions):
    pages = expected_pages()
    observed = fetcher(pages)
    if not isinstance(observed, dict) or set(observed) != {p["title"] for p in pages}:
        raise ValueError("unexpected title inventory")
    rows = []
    page_ids, revision_ids = set(), set()
    for page in pages:
        record = observed[page["title"]]
        if not isinstance(record, dict) or set(record) != {
            "page_id", "revision_id", "revision_timestamp", "mediawiki_sha1"
        }:
            raise ValueError("unexpected metadata fields")
        pid, rid = record["page_id"], record["revision_id"]
        if type(pid) is not int or pid <= 0 or pid in page_ids:
            raise ValueError("invalid or duplicate page identity")
        if type(rid) is not int or rid <= 0 or rid in revision_ids:
            raise ValueError("invalid or duplicate revision identity")
        if page["ordinal"] in OBSERVED_REVISIONS and rid != OBSERVED_REVISIONS[page["ordinal"]]:
            raise ValueError("observed revision drift")
        timestamp, digest = record["revision_timestamp"], record["mediawiki_sha1"]
        if not isinstance(timestamp, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp
        ):
            raise ValueError("invalid revision timestamp")
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{40}", digest):
            raise ValueError("invalid revision digest")
        page_ids.add(pid)
        revision_ids.add(rid)
        rows.append({**page, **record})
    return {
        "manifest_version": VERSION,
        "candidate_id": "arsenyev-dersu-modern-wikisource-ru",
        "source_index": "https://ru.wikisource.org/w/index.php?title=Дерсу_Узала/Полный_текст&oldid=5823638",
        "declared_edition": "Mixed early-edition and Rubezh 2007-derived editorial route",
        "revision_selection": "API_CURRENT_NOT_FLAGGED_STABLE",
        "chapter_count": 30,
        "index": rows[0],
        "chapters": rows[1:],
        "scope": "METADATA_ONLY_PENDING_INDEPENDENT_ACCEPTANCE",
        "prefaces_and_appendices": "EXCLUDED_FROM_CHAPTER_INVENTORY",
        "first_edition_equivalence": "NOT_VERIFIED",
        "stable_render_equivalence": "NOT_VERIFIED",
        "literary_body": "NOT_RUN",
        "editorial_rights": "UNVERIFIED",
        "size_threshold": "NOT_RUN",
        "fantlab_input_identity": "UNKNOWN",
        "corpus_admitted": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = capture()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
