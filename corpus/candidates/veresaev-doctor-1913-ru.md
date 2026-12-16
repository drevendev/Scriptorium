# Veresaev — Notes of a Doctor, 1913 (candidate, #825)

Not admitted, not measured, not a FantLab benchmark.

The [edition list 5760812](https://ru.wikisource.org/wiki/Special:PermanentLink/5760812) distinguishes the Marx 1913 vol. I historical and modernized/yo-marked renderings and the abridged 1985 edition. The [modernized preface 5760674](https://ru.wikisource.org/wiki/Special:PermanentLink/5760674) lists chapters I–XXII in order. The [scan index 5761523](https://ru.wikisource.org/wiki/Special:PermanentLink/5761523) identifies the preface/work start at printed 163 and the separate reply to critics at 344. Chapter I [5760665](https://ru.wikisource.org/wiki/Special:PermanentLink/5760665) declares 167–175 and separates Wikisource editorial notes. Chapter XXII [5760795](https://ru.wikisource.org/wiki/Special:PermanentLink/5760795) declares 339–345, inconsistent with the index; the rendered ending has a composition date, followed by the separate response. These are rendered navigation observations, not scan collation. No inference about exact physical leaves.

Wikisource identifies the original as public domain and declares CC BY-SA site terms. Keep attribution, modern editorial notes, quoted-material rights and spelling policy explicit. The historical, modernized and abridged renditions are not interchangeable. [FantLab work 564644](https://fantlab.ru/work564644?page=1) identifies the 1901 Russian work; /lp and /lp?all=1 unavailable on 2026-12-16. No reference numbers or input match established.

## Metadata-only experiment

    python -m scriptorium.veresaev_doctor_revisions --output build/repro/veresaev-doctor-source-revisions.json

Uses the existing metadata-only fetcher, with 25 fixed route titles (edition list, scan index, preface, 22 chapter routes) and five observed revision anchors. Does not request chapter contents. No source prose in output. Refuse missing/extra records, duplicate identities, invalid metadata and anchor drift; create-only receipt. Hosted candidate requires independent acceptance. Local robots.txt request failed DNS (curl 6), so actual source retrieval and full local checkout not run. No corpus threshold or literary-body claim.

Next: independently verify exact receipt, then inspect pinned ProofreadPage ranges and pp. 339–345 seam, separate authorial and later editorial material, qualify preface-inclusive and chapter-only scopes before measuring.
