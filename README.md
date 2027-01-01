# Scriptorium · Literary language reader

**See a book's language, not a made-up quality score.** Scriptorium is a Russian-first literary analyzer with a public repository. Compare dialogue, sentence rhythm, vocabulary and punctuation across measured editions — or analyze your own UTF-8 text / EPUB **locally**, without uploading it.

**[Explore the Russian Reader →](https://drevendev.github.io/Scriptorium/)** · [Compare Anna and Grin on current profiles](https://drevendev.github.io/Scriptorium/?current_left=anna&current_right=waves#profile-pair-v3) · [Current metric neighbors (11 editions; all 10 peers per book)](https://drevendev.github.io/Scriptorium/#current-neighbor-preview) · [See the real measured Robinson Crusoe translation](https://drevendev.github.io/Scriptorium/?book=shishmareva#measurements) · [Profile-corrected comparison examples](https://drevendev.github.io/Scriptorium/profile-pair-anna-beketova.html)

### Analyze your own writing in two commands

Python **3.13+**; run from a checkout (no account, telemetry, manuscript upload or runtime API required):

```bash
python -m pip install .
scriptorium analyze manuscript.txt --format html --output report.html
```

Open `report.html` locally; use `--output analysis.json` for a reproducible JSON result. The standalone HTML renderer rejects saved JSON rows that relabel any of its 29 registered metrics' units or definition evidence (for example, punctuation rates mislabelled as percentages); this checks internal declarations, **not** the authenticity of source hashes or FantLab parity. For private text on stdin (without creating a manuscript file):

```bash
cat manuscript.txt | scriptorium analyze - --format html --output report.html
```

Only the explicit `-` reads a pipe/redirect, not an interactive terminal. Stdin is limited to 32 MiB, must be UTF-8 and never becomes a corpus upload. The derived report has no source prose; `--output` refuses to overwrite existing output. Avoid piping private results to external services. The analyzer also supports source-free Markdown/CSV, unencrypted EPUB and local pair comparison. **[Commands and examples ↓](#try-your-own-text)** · [EPUB security and limits](docs/PRIVATE_EPUB.md) · [Offline Reader preview](docs/READER_PREVIEW.md).

**Private HTML dialogue chart:** each locally generated HTML report now includes a source-bound, no-JavaScript 0–100% dialogue-character bar alongside its exact numeric table and punctuation chart. The denominator is **non-whitespace characters**, not sentences; the unfilled region is not necessarily narration. Missing values say unavailable rather than drawing a zero bar, and short-excerpt and FantLab-parity caveats remain visible. The metric engine, JSON/CSV contracts and input privacy are unchanged.

### What the numbers do — and do not — mean

Measured counts and rates are **inferred Scriptorium metrics**, not a verified reimplementation of FantLab's hidden algorithms. The original input editions used by FantLab have not been identified, morphology still has documented unknowns, and **M2 parity remains 0/5**. `NOT_RUN` means unavailable, not zero. Short excerpts can be analyzed privately but do not qualify for the ≥300,000-character parity/author-profile corpus. Never assume web availability gives reuse rights; the public Reader stores derived values and provenance, **not book prose**.

This repository serves two different experiences: [branch-root Pages Reader](https://drevendev.github.io/Scriptorium/) and the separately generated local/CI `build/site` Reader. GitHub merges and CI builds alone are **not** independent live-site or mobile-visual verification; current browser `LIVE_VERIFIED` / `VISUAL_VERIFIED` remains **NOT_RUN**. [Full project gates](project/PROJECT_MANIFEST.md) · [Current task state](project/STATE_AND_QUEUE.md) · [Historical Reader release notes](docs/reader-history.md).

## Detailed capabilities and evidence

**[Browse the six-work punctuation diagnostic (HTML) →](https://drevendev.github.io/Scriptorium/punctuation-gap.html)** · [Source-free JSON (84 observations)](https://drevendev.github.io/Scriptorium/assets/punctuation-gap.json). The English evidence view needs no installation; the installed Reader can regenerate it offline. [Separate Hyperboloid diagnostic (14 observations)](punctuation-gap-hyperboloid.html) · [JSON](assets/punctuation-gap-hyperboloid.json).

**Offline punctuation denominator diagnostic:** `scriptorium punctuation-gap --format markdown --output punctuation.md` (or `--format json`) replays 42 retained punctuation observations from Anna Karenina (current v2), Klim Samgin (notes-inclusive witness) and Running on Waves. It holds each Scriptorium event count fixed and substitutes only FantLab’s displayed word total, reporting all narrower, wider and unchanged absolute gaps, not just favorable examples. Neither this arithmetic nor agreement establishes FantLab's original input, tokenization, punctuation rules or M2 parity. The installed Reader uses the exact bundled aggregate evidence blobs and verifies each Git blob digest before use; no book download or source prose is involved. To replay from a specific checkout instead, pass `--root /path/to/Scriptorium`; missing or altered receipts are refused without falling back to bundled evidence. Add `--extended` for 84 observations across six works, including Silver Dove, Brothers Karamazov and Resurrection with separately dated public display references; the default three-work report remains unchanged. Use `scriptorium punctuation-gap --extended --format html --output punctuation.html` for a standalone, offline, mobile-scrollable report with all 84 rows and source evidence; open the file in a browser. No JavaScript or network needed. For a separate, contrasting witness, run `scriptorium punctuation-gap --hyperboloid --format html --output hyperboloid.html`: 14 observations against [FantLab's Hyperboloid analysis](https://fantlab.ru/work44824/lp), observed 2026-12-30. This opt-in scope does not change the default/extended reports; its public projection is separate.

**[Inspect signed differences between two frozen books →](https://drevendev.github.io/Scriptorium/works/two-full-work-differences/)** — the source-backed comparison now shows seven rate/mean deltas (Verne minus Grin), with explicit percentage-point units and an accessible table. These are descriptive differences, not quality scores or evidence of FantLab parity. The dedicated two-book page reads in Russian (book/translator names, all ten metric labels, seven signed differences and download controls). Every displayed metric now links to its exact Russian methodology definition, and the first-screen navigation opens the 29-metric guide. The underlying canonical JSON/CSV, hashes and scientific statuses stay unchanged. No manuscript text is published.

**[Four-book native N comparison →](https://drevendev.github.io/Scriptorium/n-uncertainty.html#n-three-work)** — accessible, no-JavaScript bars and exact count/rate table across two Tolstoy and two Grin full works. *Road to Nowhere* adds a fourth independently checked pinned `pylem==0.0.18` native witness: 65,072 word tokens; 17,352 N-only (26.67%); 4,469 mixed N (6.87%). The [original CI evidence and SHA-256 receipt](https://github.com/drevendev/Scriptorium/pull/617#issuecomment-7086364319) back a **separate source-free public JSON projection**. N candidate rates are not noun/cardinal assignments, author scores or FantLab parity (M2 0/5). The `n-compare` command below replays only the two Tolstoy receipts; `n-four` replays all four reviewed receipts.

**[Complete Beketova translation report](https://drevendev.github.io/Scriptorium/beketova-complete.html)** — 24 measured fields, five dictionary-dependent NOT_RUN, exact JSON and CSV, and dialogue/narration sentence-length comparison. The default catalogue retains the historical 11-field Beketova projection. [Enable the expanded catalogue](https://drevendev.github.io/Scriptorium/?catalog=all&catalog_expanded=1#books) to use the verified 24 measurements in filters, charts, the individual register and compact comparison (9/9 jointly measured for Anna/Beketova instead of 7/9). The full 29-field pair table starts historical and has its own separate switch; that switch is not persisted in URLs. The default metric-neighbor list and author/tag profiles retain their historical snapshot; the separate current v4 neighbor preview links to current v3 comparisons. The [expanded catalogue CSV](https://drevendev.github.io/Scriptorium/assets/scriptorium-ru-expanded-metrics.csv) contains 316 fields (262 numeric, 54 missing) across the same 11 editions. No French-original analysis or FantLab parity is claimed.

**Compare any two measured editions in the [Reader](https://drevendev.github.io/Scriptorium/#pairs):** the selected chart is accompanied by the other core rhythm measures (word length, sentence length and dialogue share). Each chart has its own zero-based scale, named editions and translators, units, signed descriptive differences and a table alternative. Open **«Все 29 показателей · точная таблица»** for all registered fields, exact source decimal strings, ABSENT/NOT_RUN/UNAVAILABLE and signed rate/mean deltas. Download the full 29 definitions as versioned **JSON, CSV or Markdown**, including missing statuses, exact decimal strings, edition/source evidence and signed rate/mean deltas. Markdown is a portable human-readable report with all 29 fields, source hashes and profile versions; no manuscript or network request is needed to generate it. Downloads retain all rows even with the shared-only filter enabled. Import CSV numeric columns as text to preserve full precision; the existing nine-field table and downloads retain their format. The installed report below also covers all 29 fields.

**Opt-in expanded offline comparison (24 Beketova measurements):** `scriptorium measured-pair anna beketova --expanded-beketova --format html --output pair.html`. JSON, CSV and Markdown use the same reviewed aggregate evidence. The option derives a separate pinned snapshot (316 registered rows, 262 numeric, 54 unavailable) from the unchanged historical snapshot and the exact #781 receipt. This CLI option does not change default measured-pair output or historical voice/tag inputs; the web catalogue has its own explicit opt-in; five dictionary-dependent fields remain NOT_RUN. The snapshot identifier is the Git-blob SHA-1 of the reproducibly generated bytes, not a new source edition or parity result.

**Find a metric in the complete comparison:** open «Все 29 показателей · точная таблица» and search by Russian label, metric ID or unit (e.g. `1000 запятые`). Search combines with shared-only filtering, reports the visible count and never changes charts, the nine-field table, URLs or full 29-field downloads.

**Export or verify the current full measurement catalogue as CSV:** with an installed Reader, download either [historical CSV (298 rows)](https://github.com/drevendev/Scriptorium/blob/60d4fd9b77d2b5b532c0d100233e7099a17f1a6b/assets/scriptorium-ru-measured-metrics.csv) or [expanded historical CSV (316 rows)](https://github.com/drevendev/Scriptorium/blob/60d4fd9b77d2b5b532c0d100233e7099a17f1a6b/assets/scriptorium-ru-expanded-metrics.csv) as raw bytes named `historical.csv`, and save the [exact #817 receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json) as raw JSON `anna-replay.json`. Run `python -m scriptorium.reader_current_catalog --catalog historical.csv --receipt anna-replay.json --output catalogue-v3.csv`, then repeat with `--check catalogue-v3.csv` instead of `--output` to verify exact bytes. No repository checkout is required; the input digest selects the variant and changed inputs are refused. Do not combine `--catalog` with `--root` or `--expanded`. Alternatively, from the repository root, save the [exact #817 receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json) locally as `anna-replay.json`, then run `python -m scriptorium.reader_current_catalog --receipt anna-replay.json --output catalogue-v3.csv`. Add `--expanded` for 316 instead of 298 rows (262 instead of 249 numeric values). The separate v3 export binds the original catalogue and current receipt, keeps the five missing Anna values and every historical measurement except the verified dash rate (40.59281699448318 per 1,000 words). Import numeric columns as text. Historical CSV v1/v2 and all public Reader defaults remain unchanged; diagnostic only, M2 0/5.

**Export current evidence without a separate receipt download:** `python -m scriptorium.reader_current_snapshot --bundled-current --output current-snapshot.json` uses only the installed Reader; add `--expanded-beketova` for the expanded variant. For CSV, run `python -m scriptorium.reader_current_catalog --bundled-catalog historical --bundled-current --output current.csv` using only the installed Reader; select `expanded` for the 316-row variant. The package checks the exact historical CSV blob and the reviewed replay receipt before exporting. The existing `--catalog historical.csv` and checkout modes remain available. CSV output stages and flushes complete UTF-8 bytes before atomic create-only publication; the destination filesystem must support hard links. Missing parent directories are created, and an existing destination is never replaced. Repeat either command with `--check` instead of `--output` to verify its exact bytes. Do not combine `--bundled-current` with `--receipt`; both routes use the same validated aggregate evidence and retain the historical snapshots and M2 0/5.

**Compare current profiles immediately after installing the Reader:** no checkout or additional evidence download is needed with the explicit `--bundled-current` option. Try `scriptorium measured-pair anna waves --bundled-current --format html --output pair.html`, `scriptorium metric-neighbors anna --bundled-current --pool-sensitivity --format html --output neighbors.html`, or `scriptorium cohort-weighting --bundled-current --format html --output cohort.html`. The wheel includes the exact already-reviewed #817 aggregate receipt, checked by byte length and Git blob digest before use. Outputs are identical to the explicit `--current-anna-receipt` path below; historical defaults and scientific limits are unchanged (M2 0/5). Do not combine the two receipt options.

**Use the current eight-work cohort offline:** `scriptorium cohort-weighting --current-anna-receipt work270306-current-profile-diagnostic.json --format html --output cohort-v3.html` restores Anna using the [exact reviewed receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json). Download its raw JSON first. Five metrics, five author groups and 65 exclusion folds; JSON is also supported. Private descriptive diagnostic only.

**Check how author representation affects measured averages offline:** `scriptorium cohort-weighting --corrected-profiles --format html --output cohort-v2.html` compares seven compatible measured originals, five author groups, five metrics and 60 exclusion folds. Historical Anna is explicitly excluded because its metrics-v3 / punctuation-v1 differ from the selected v4/v2 profiles. JSON is the default; the corrected path binds both exact snapshot identities. The old command without the flag retains the eight-work historical JSON and mixed-profile averages for reproducibility only. No checkout, book text or network required for installed Reader; no genre, rights clearance, author attribution, confidence intervals or FantLab parity is established. [Method and selection limits](docs/TAG_PROFILES.md).

**Find profile-compatible metric neighbors offline:** `scriptorium metric-neighbors waves` ranks up to three other measured editions by equally weighted range-normalized differences in dialogue share, sentence length and comma rate. `--format json` retains both pinned snapshot identities, candidate pool, exclusions and exact source values; `--expanded-beketova` selects the expanded evidence snapshot. Historical Anna has no compatible peer and is explicitly excluded from the other ten editions’ pools. This is a separate corrected diagnostic; the historical browser neighbor list is unchanged. The [corrected static v2 summary](https://drevendev.github.io/Scriptorium/#corrected-neighbor-preview) is a separate, no-JavaScript projection of the 11-edition historical snapshot. No author attribution, quality score or FantLab parity.

**Restore Anna Karenina to the compatible neighbor pool (opt-in current replay):** use the exact [reviewed #817 JSON receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json) saved locally as `anna-replay.json`. Run `scriptorium metric-neighbors anna --current-anna-receipt anna-replay.json --sensitivity --format html --output anna-neighbors.html`. All eleven measured editions can now participate in this diagnostic ranking on the same recorded profiles. The separate v4 catalogue JSON is available via `python -m scriptorium.reader_current_snapshot --receipt anna-replay.json --output current-snapshot.json`; both commands accept `--expanded-beketova`. To verify a saved current snapshot without modifying it, repeat the module command with `--check current-snapshot.json` instead of `--output`; keep the same variant and exact receipt. A different variant, reformatted JSON or changed observation is refused. They require exact receipt bytes, preserve the original snapshots, retain all missing fields and refuse to overwrite output. The [separate current v4 web ranking](https://drevendev.github.io/Scriptorium/#current-neighbor-preview) projects the same 298-field variant without JavaScript; all 11 editions have 10 compatible peers (110 ordered baseline positions). The first three are visible by default; disclose places 4–10 with the native “Ещё 7 редакций” control. Each of the 110 neighbor names opens the corresponding current v3 comparison, including the expanded Beketova evidence, while the ranking itself still uses the 298-field snapshot. Historical v1/v2 rankings, other Reader comparisons and filters remain unchanged. This is not a new corpus edition, author attribution or FantLab parity.

**Open an offline metric-neighbor report in your browser:** `scriptorium metric-neighbors waves --sensitivity --format html --output neighbors.html` renders the exact same corrected rankings, all three omission folds, compatible pool, exclusions and snapshot/edition evidence in a standalone printable HTML file. No network, manuscript, new measurement or attribution claim. Omit `--sensitivity` for the baseline ranking only.

**Export metric neighbors to a spreadsheet:** `scriptorium metric-neighbors waves --sensitivity --format csv --output neighbors.csv`. Filter `record=neighbor` for baseline ranks and exact displayed distances, `record=omission` for leave-one-metric-out ranks, and `record=anchor` for measured values, pool/ranges/exclusions and evidence. A no-peer report still contains its anchor; an empty fold has a status row. Blank fold metric cells are not zero: the fold report carries only ranks and distances. CSV uses UTF-8 BOM/CRLF, preserves the selected snapshot and optional current Anna receipt, escapes formula-like text, and never overwrites an existing file. Import identifiers as text. No new measurements or authorship claim.

**Rank all compatible editions:** After saving the exact reviewed receipt above as `anna-replay.json`, run `scriptorium metric-neighbors waves --current-anna-receipt anna-replay.json --all-peers --sensitivity --format csv --output all-neighbors.csv`. This exports every compatible peer and every omission-fold ranking rather than truncating to three. With the reviewed current Anna receipt, each of the 11 editions has 10 peers (110 ordered baseline positions across all anchors). Historical mixed-profile Anna still has no peers. The same distances, pool, exclusions and top-three sensitivity verdicts are preserved; the opt-in report schema is distinct. All four report formats support the flag. This is expanded comparison coverage, not new text measurements or author attribution.

**Verify a saved metric-neighbor ranking:** run `scriptorium metric-neighbors waves --current-anna-receipt anna-replay.json --all-peers --sensitivity --format csv --check all-neighbors.csv` for the preceding example. Keep the same anchor, snapshot/receipt, scope, sensitivity and format options; omit `--current-anna-receipt` only if the saved report was generated in historical mode. The exact regenerated UTF-8 bytes must match (including CSV BOM and CRLF); edited, truncated, extended, wrong-mode or nonregular/symlink files are refused. JSON, Markdown, HTML and CSV are supported. The check is read-only and does not print the report or imply source identity, statistical confidence or FantLab parity.

**Check metric-neighbor sensitivity offline:** `scriptorium metric-neighbors waves --sensitivity` shows three two-metric rerankings, each omitting one metric while preserving the original compatible pool and ranges. On both pinned snapshots, only two of ten rankable anchors retain the same first neighbor under all three omissions; only Road to Nowhere retains its entire top-three membership (ignoring order). These are descriptive feature-choice checks, not statistical confidence. The existing command without `--sensitivity` retains its original report. Historical Anna has no compatible peers.

**Check catalogue sensitivity:** the [current v4 neighbor preview](https://drevendev.github.io/Scriptorium/#current-neighbor-preview) summarizes how rankings change when one compatible edition is removed and the three metric ranges are recomputed. The first-neighbor change denominator excludes removal of the original winner and unranked folds; maximum rank shift includes every ranked fold. For the full offline report, save the exact current Anna receipt as `anna-replay.json` and run `scriptorium metric-neighbors silver --current-anna-receipt anna-replay.json --pool-sensitivity --format html --output pool.html`. JSON and CSV include all fold rankings, and `--check pool.html` with identical options (instead of `--output`) verifies the saved report. `--pool-sensitivity` implies all peers and cannot be combined with `--sensitivity`. [Method and export details](docs/NEIGHBOR_POOL_SENSITIVITY.md). The web preview uses the same 298-field variant; descriptive only, not confidence or authorship.

**Verify a saved offline edition comparison:** repeat the original `scriptorium measured-pair anna beketova --format json` command with `--check pair.json` instead of `--output pair.json`. Keep the same ordered pair, format, snapshot variant and profile flags (including the exact #817 receipt for current comparisons). JSON, HTML, Markdown and CSV are supported. The command succeeds silently only for exact UTF-8 bytes, including CSV BOM/CRLF; changed, reformatted, missing or different-profile reports are refused without writes. This is reproducibility, not proof of FantLab parity or source rights.

**Compare any two measured editions offline:** `scriptorium measured-pair --list` lists eleven installed edition keys; `scriptorium measured-pair anna beketova --format markdown` displays all 29 registered fields, missingness and signed rate/mean deltas. Use `--format json --output pair.json` for exact decimal strings, edition/translator identities and source hashes. Use `scriptorium measured-pair anna beketova --format html --output pair.html` to open a standalone visual report with three shared-scale comparisons, all 29 exact rows, explicit missing states and edition provenance. Use `scriptorium measured-pair anna beketova --format csv --output pair.csv` for the same 29 definitions in a UTF-8 BOM / CRLF spreadsheet export, with exact decimal strings, missing statuses and repeated edition/profile evidence. Import numeric columns as text to avoid spreadsheet rounding. HTML and Markdown also summarize the four numeric coverage states (both, left only, right only, neither) and the separate count of defined deltas. This installed CSV has its own versioned schema; the browser CSV and installed JSON are unchanged. For `analyze`, `compare`, `epub` and `measured-pair`, CSV redirected from stdout retains the same UTF-8 bytes and record terminators as `--output` (a shell that decodes/re-encodes native output can still change bytes). No checkout or manuscripts required. Descriptive only, M2 0/5.

**[Four novels, two lexical pairs →](https://drevendev.github.io/Scriptorium/lexical-pairs.html)** — compare the reviewed Grin pair with Bely’s *Silver Dove* and Tolstoy’s *Hyperboloid* on three common scales. Source-free diagnostic aggregates only; no authorship or parity claim. The cross-author JSON retains the exact edition pins and #645 acceptance receipt. The [complete two-pair table](https://drevendev.github.io/Scriptorium/lexical-pairs.html#all-aggregates) includes all 13 retained aggregate fields and signed descriptive differences for three normalized metrics. [Download both pairs as CSV](https://drevendev.github.io/Scriptorium/assets/lexical-pairs.csv), with edition hashes, units, missing-field labels and CI provenance.

**[Compare rare and frequent word forms →](https://drevendev.github.io/Scriptorium/lexical-pairs.html#frequency-bands)** — five frequency bands for two frozen Russian texts, separate type/token denominators and a [source-free JSON receipt](https://drevendev.github.io/Scriptorium/assets/bely-tolstoy-frequency-diagnostic.json) and [spreadsheet-ready CSV](https://drevendev.github.io/Scriptorium/assets/bely-tolstoy-frequency-diagnostic.csv). Length-sensitive diagnostic extension; no author identification, corpus admission or FantLab parity.

**[Compare four books at equal token counts →](https://drevendev.github.io/Scriptorium/lexical-pairs.html#four-work-richness)** — three shared-scale charts (100, 1,000, 10,000 tokens), all twelve exact expectations and separate reviewed Grin and [Bely–Tolstoy richness receipts](https://drevendev.github.io/Scriptorium/assets/bely-tolstoy-richness-diagnostic.json). A descriptive surface-form extension, not a quality ranking, author profile, statistical test or FantLab parity. No source prose or individual word forms.

**[Compare random and contiguous 1,000-token samples →](https://drevendev.github.io/Scriptorium/lexical-pairs.html#contiguous-richness)** — four frozen works, exact means, minima, maxima and window counts with separate source-free [Grin](https://drevendev.github.io/Scriptorium/assets/grin-windows-diagnostic.json) and [Bely–Tolstoy](https://drevendev.github.io/Scriptorium/assets/bely-tolstoy-windows-diagnostic.json) JSON receipts. [Within-book variation](https://drevendev.github.io/Scriptorium/lexical-pairs.html#window-dispersion) adds population standard deviation for the same four works, with an independent aggregate JSON receipt and a [complete four-edition CSV](https://drevendev.github.io/Scriptorium/assets/four-work-window-dispersion.csv) (UTF-8; exact moments, method and replay identities; import numeric columns as text to preserve precision). Overlapping windows are dependent descriptive observations, not confidence intervals, FantLab UASZ or author identification.

**View UASZ-3000 through your own text offline:** `scriptorium uasz-dynamics manuscript.txt --dictionary dictionary.txt --dictionary-profile my-dictionary-v1 --format html --output uasz.html`. A UTF-8 dictionary with one word per line is required. JSON (the default) retains every complete step-one window count; HTML summarizes at most 120 contiguous bins with minimum, maximum, mean and a table. Shorter than 3,000 words means unavailable, not zero. Source/dictionary fingerprints are recorded, not their words; keep private reports private. Inferred candidate only: the original FantLab dictionary and plotting policy remain unknown.

**Analyze an EPUB directly:** `scriptorium uasz-dynamics book.epub --input-kind epub --dictionary dictionary.txt --dictionary-profile my-dictionary-v1 --format html --output uasz.html`. JSON, CSV and HTML outputs and exact replay checks work with this explicit input kind. The report binds the extracted UTF-8 XHTML-spine body, not the EPUB archive; equivalent staged TXT produces identical bytes. No intermediate text file, source words or dictionary words are emitted. Stdin remains UTF-8 text only; encrypted or unsupported EPUBs are refused. [Extraction limits](docs/PRIVATE_EPUB.md).

Export every complete window with `--format csv --output uasz.csv` using the same input arguments. The UTF-8 CSV contains metadata and window records; filter `record=window` for exact numeric counts and zero-based half-open word-token intervals. No complete windows means no window records, status `INSUFFICIENT_TOKENS` and a blank mean; an observed zero remains numeric. The source and normalized dictionary fingerprints, profile IDs and inferred-method boundary are retained. Formula-like text labels are apostrophe-prefixed for spreadsheet safety. Import fingerprints and labels as text and keep this private series private. CSV file output streams rows into an atomic create-only destination. It computes the rolling series once, temporarily spools only derived numeric counts in 4,096-count batches, and replays them after the metadata. The temporary file is closed on success or failure; a writable system temporary directory and disk space are required. Window-series RAM is bounded independently of book length, but the input text and dictionary are still retained in memory. Native stdout emits the same canonical UTF-8 bytes as file output for JSON, CSV and HTML, independent of Python's text-stream encoding and newline conversion (use a byte-preserving shell redirection). Stdout still buffers the report; the bounded numeric spool is used only for CSV file output and replay.

Save the canonical JSON with `--format json --output uasz.json`, then repeat the same text and dictionary arguments with `--check uasz.json` instead of `--output`. This read-only check regenerates the entire report and requires identical UTF-8 JSON bytes (including the final newline); reformatted or edited reports fail. It binds the original text bytes, current algorithm and normalized dictionary set/profile, not the dictionary's raw file ordering or bytes. Even book-scale reports larger than the scalar report limit are supported; the saved file read is bounded by the regenerated JSON size. For a saved CSV, repeat the same arguments with `--format csv --check uasz.csv` instead of `--output`. This compares canonical UTF-8 rows (including CRLF endings) incrementally, refuses truncation, appended or changed bytes, and never modifies the saved report. The same private numeric spool is used; CSV rows are not buffered in memory. For a saved HTML chart, repeat the same arguments with `--format html --check uasz.html` instead of `--output`. This verifies the exact rendered summary, source and normalized dictionary fingerprints; it does not independently validate every individual window count. Use JSON or CSV to verify the complete series. A successful replay is not edition, rights or FantLab parity proof.

**Compare contiguous lexical richness in your own texts offline:** `scriptorium lexical-windows left.txt right.txt --window-size 1000` reports aggregate distinct-form counts across complete overlapping windows; use `--format json --output windows.json` for a create-only machine-readable report or `--format csv --output windows.csv` for two aggregate rows with optional dispersion and random-baseline fields. Use `--format html --output windows.html` for a standalone visual report with a shared scale, exact aggregate table and private input evidence, without scripts or uploads. Add `--random-baseline` to compare each contiguous mean with the expected number of distinct forms at the same sample size, ignoring order, and see signed absolute and relative differences. Add `--dispersion` for population standard deviation across complete windows (not a confidence estimate). Shorter-than-window inputs remain missing, not zero. To verify a saved report, repeat the same ordered sources, source kinds, window size, optional baseline/dispersion flags and format with `--check windows.json` instead of `--output windows.json`. JSON, CSV, HTML and Markdown are supported; the check compares exact UTF-8 bytes, refuses changed/nonregular/symlink files and never writes or prints the report. It binds the normalized input identity represented by the report, not raw archive bytes, rights or FantLab parity. [Method and privacy limits](docs/LEXICAL_CONTRAST.md#compare-contiguous-windows-in-your-own-texts-installed-reader). Private extension only, not FantLab UASZ or author identification.

**Compare equal-token lexical richness in your own texts offline:** `scriptorium lexical-richness left.txt right.txt --sample-size 1000 --format html --output richness.html` creates a standalone local report with paired meters, exact values and input evidence. Markdown (default), JSON and CSV are also available. Repeat the same arguments with `--check richness.html` instead of `--output richness.html` to verify exact saved UTF-8 bytes without writing or printing the report. JSON, CSV and HTML include normalized input fingerprints; historical Markdown checks only the displayed aggregates, not text identity. Short samples are explicitly missing when either text has insufficient tokens; no manuscript words or paths are included. This is the existing private random-position extension, not a contiguous window, statistical confidence estimate or FantLab parity. [Method and privacy limits](docs/LEXICAL_CONTRAST.md#equal-token-lexical-richness-separate-private-extension).

**Compare a book with your own draft, without converting EPUB:** `scriptorium lexical-windows book.epub draft.txt --left-kind epub --right-kind text --window-size 1000 --random-baseline --dispersion --format html --output book-vs-draft.html`. The same two source-kind flags work with `lexical-richness` and `distinctives` (the latter also requires distinct declared edition IDs for different texts). Both inputs may be EPUB; omit both flags for two UTF-8 texts. Reports use extracted-body identity, not EPUB archive identity; see [local lexical comparison and its limits](docs/LEXICAL_CONTRAST.md). Keep your private reports local.

**Read both reviewed lexical pairs offline:** `scriptorium lexical-pairs --root . --format markdown` prints all 13 aggregate fields, three signed deltas, and edition/source identities without opening any books. Use `--format html --output pairs.html` for a standalone browser report with three fixed-scale comparisons, exact values and print styling. Use `--check assets/lexical-pairs.csv` for byte-exact CSV replay or explicit paths to the two reviewed JSON receipts. [Offline instructions](docs/LEXICAL_CONTRAST.md#read-both-reviewed-pairs-from-the-installed-cli). For a no-checkout preview, see the [standalone bundle instructions](docs/LEXICAL_PAIRS_OFFLINE.md) and the [Reader package workflow](https://github.com/drevendev/Scriptorium/actions/workflows/reader-package.yml); the artifact is available only on successful runs that produce it, with seven-day retention. Diagnostic only, not author identification or FantLab parity.

**[Two real Grin novels: lexical comparison →](https://drevendev.github.io/Scriptorium/lexical-grin.html)** — an accessible no-JavaScript Reader with measured type Jaccard (23.19%), token-frequency overlap (59.84%), Jensen–Shannon divergence (0.293793 bits) and exact source/CI receipts for *Road to Nowhere* and *Running on Waves*. The page publishes **only numeric aggregates** from the reviewed #613 pinned-source replay: no source prose, per-form word lists or rare-form hashes. The original private v1 report still has `public_release_ready=false`; this separately reviewed public projection remains **diagnostic only**, with corpus admission `NOT_VERIFIED`, unknown FantLab input identity and M2 **0/5**. The source works are public-domain Russian originals; publication of other edition material or manuscripts is not implied. Download the [spreadsheet-ready CSV](https://drevendev.github.io/Scriptorium/assets/grin-lexical-diagnostic.csv) for exact aggregate values, both edition identities, units, CI provenance and scientific limits; the original JSON remains unchanged. The [equal-token richness section](https://drevendev.github.io/Scriptorium/lexical-grin.html#equal-token-richness) adds expected distinct forms at 100, 1,000 and 10,000 tokens, with a separate source-free JSON receipt from #702. It is descriptive, not an author score or statistical confidence estimate. On narrow screens the full three-column evidence table has a visible horizontal-scroll instruction and a keyboard-focusable region; A4 print fits the table without truncating the right-hand book.

**Replay the Tolstoy AOT/pylem N comparison offline:** `scriptorium n-compare --root . --format markdown` reads only the two reviewed, source-free native receipts and shows N-only, mixed-N and any-N token shares and signed percentage-point differences. Use `--format html --output native-contrast.html` for a standalone, accessible, printable page without JavaScript, or `--format json` / `--format csv --output native-contrast.csv` for machine-readable, create-only exports. The command verifies exact Git blob identities before computing; it does **not** rerun pylem, recover noun/cardinal assignments or establish FantLab parity. See [offline method and verification](docs/LOCAL_ANALYSIS.md#replay-the-pinned-two-book-native-n-diagnostic-offline).

**Replay all four full-work AOT/pylem N witnesses offline:** `scriptorium n-four --root . --format markdown` validates the frozen Grin and Tolstoy projections by their reviewed Git blob IDs, then reports N-only, mixed-N and any-N shares, same-author signed percentage-point differences and exact native/source SHA-256 identities. `--format json` or `--format csv --output four-native-n.csv` creates a reproducible, source-free export. No book text, noun/cardinal disambiguation or FantLab parity is implied (M2 0/5).

**Reader comparison coverage:** the fixed two-book page now distinguishes actual numbers, explicit `NOT_RUN`, and metrics absent from a source record. Of 29 registered definitions, Grin has 23 numeric values, four `NOT_RUN` and two absent entries; the Beketova edition has 11 numeric values and 18 absent entries. Ten metrics are numeric in both, including seven with meaningful normalized/mean signed deltas. Missing is never zero, and the figures are diagnostic/inferred, **not FantLab parity** (M2 0/5).

**[How to read the 29 metrics →](https://drevendev.github.io/Scriptorium/metrics.html)** — Russian-language, no-JavaScript guide to current inferred formulas, exact units, dictionary requirements, punctuation edge cases and FantLab definition evidence. Each metric name in the interactive single-book and paired tables links to its exact definition; the full guide is also available without JavaScript. Every field remains **inferred** (or an explicitly labeled Scriptorium extension), not source-matched parity. Each definition now shows catalogue coverage: numeric observations (including zero), explicit NOT_RUN, unavailable and absent rows, separately, across the measured editions.

**Evidence gallery search:** use Cyrillic or familiar Latin transliteration of Russian book and author names (for example, `Гарина Гиперболоид` or `Giperboloid Garina`); mixed-script and unordered terms work locally, without uploads or fuzzy translation. Results remain filtered by actual source-backed catalogue metadata; this is navigation only, not an evidence or parity score. The **Evidence type** control now distinguishes measured full-work reports from comparisons, as well as excerpts and provenance-only research leads; those facets do not imply FantLab parity.

**Reader metric availability:** select **«Есть измерение показателя»** to show only measured editions with a real numeric observation for one of the seven comparable Reader metrics. Zero is included; `NOT_RUN`, null and pending books are not. The facet combines with author, language, search and sorting, persists in safe `available_metric` links, and contextual two-book comparisons open on the chosen metric. This is source-backed navigation, **not** FantLab parity or a literary-quality ranking.

**Reader selected-metric sorting:** after selecting a verified available metric, sort the currently shown measured editions ascending or descending by the **exact** source-derived numeric observation (not its rounded display). The live DOM, keyboard order and shareable `catalog_order=metric_asc|metric_desc` URL agree; resetting the facet removes stale metric ordering. This is diagnostic navigation, not quality ranking or FantLab parity.

**Reader metric values:** after choosing an available comparison metric, the verified Reader shows the measured value and unit (rounded for display, with approximations marked and small nonzeros distinguished from zero) on each visible measured card, plus the min–max range and sample median for the **currently displayed** measured editions (odd/even and one-edition cases are handled explicitly). Clearing the facet restores the original static coverage copy. The range is diagnostic navigation, not a literary-quality ranking, uncertainty estimate or FantLab parity claim. `NOT_RUN` cannot become zero.

**Catalogue to chart:** selecting a real observed metric now offers a direct link to its existing labelled, source-backed chart and exact-value table. The URL preserves the catalogue's author, language, search and ordering choices for return navigation. **Scope differs:** the chart deliberately includes *all measured editions*, but highlights the verified current catalogue subset in both bars and the accessible table. The global 11-edition minimum/median/maximum, separate chart permalink and CSV remain complete; a separate **«Скачать только выделенные · CSV»** action on verified catalogue-to-chart routes exports exact single-metric values for just the highlighted measured editions, with source/edition evidence and an explicit `catalog_highlight` scope in `scriptorium-ru-chart-subset-csv-v1`; the original chart CSV remains byte-identical; a **separate, responsive card** describes only the highlighted subset (min/median/max and measured N), alongside a clearly titled all-edition statistics card; missing values never become zero. Clearing the catalogue removes both highlighting and the subset summary. Missing measurements remain unavailable, never zero; no FantLab parity or quality score is implied.

**Reader catalogue CSV:** filter, search and sort the public catalogue, then choose **«Скачать метрики показанных книг (CSV)»**. The download contains only measured editions in the current visible order, with source hashes and evidence labels. Unmeasured research leads yield no CSV rows; the original 298-row offline CSV remains available unchanged.

**Vocabulary measurements in Reader/CSV:** unique, dictionary and out-of-dictionary word-form totals use **words**; UASZ-3,000/10,000/100,000 uses **unique dictionary forms per window**. They are different units, not interchangeable counts or rates. Missing dictionary-dependent observations stay unavailable, never zero. The unit names follow the installed 29-metric catalogue; neither label implies FantLab parity.

**Look up metrics offline (English or Russian):** `scriptorium metrics --lang ru` shows the same 29 definitions with Russian labels matching the public glossary; canonical units, IDs and scientific status stay unchanged. The installed `scriptorium metrics` command lists all 29 engine-defined IDs, units, evidence labels and dictionary requirements, while `scriptorium metrics fantlab.dialogue.share_percent --format json` inspects a single definition without opening or uploading a manuscript. See [local analysis and the metric catalog](docs/LOCAL_ANALYSIS.md). These are **inferred/extension definitions, not FantLab parity**.

**[Inspect which 1775 pages are actually measured →](https://drevendev.github.io/Scriptorium/#trusov-coverage)** — a no-JavaScript, keyboard-accessible source coverage table separates the 145 interior Pages from one unresolved opening Page and four unresolved ending Pages. Page count is not percent-of-text coverage; the full translated body and translation-pair comparison are still unavailable.

**[Robinson Crusoe: two Russian editions →](https://drevendev.github.io/Scriptorium/robinson-pair.html)** — 29 fields (22 jointly numeric), five labelled charts and the exact source-free JSON from accepted #664. The 150-Page Trusov assembly is inferred, not a collated complete body; unequal narrative coverage, orthography, chronology and intermediary language prevent translator-effect inference. No corpus or M2 promotion.

**[Dash positions in four Russian works →](https://drevendev.github.io/Scriptorium/dash-comparison.html)** — source-bound counts, native rates, separate displayed-word sensitivity and exact aggregate JSON from #748–#750. [Download the complete four-work CSV](https://drevendev.github.io/Scriptorium/assets/four-work-dash-diagnostic.csv) (UTF-8, four rows, explicit native and displayed-word denominators, signed/absolute gaps, body and CI identities). Import numeric columns as text to preserve the published decimals. Diagnostic only: unknown FantLab input, no classifier tuning or M2 promotion.

**Historical catalogue profile correction:** Anna Karenina’s retained 28 fields were generated under `scriptorium-metrics-v3` / `scriptorium-punctuation-v1`, not the v4/v2 labels in the old CSV and Reader snapshot. The same 269,358-word witness has 12,545 historical dash events and 10,934 in the separately verified v2 calculation. The 1,611 internal ASCII hyphens explain that difference; the numbers and historical recommendations are not rewritten. From a repository checkout, run `python -m scriptorium.reader_profile_correction --output catalogue-v2.csv` (add `--expanded` for the Beketova expansion). The create-only v2 CSV preserves every numeric and missing-value lexeme, identifies the exact input catalogue blob, and corrects the historical profile metadata with a pinned [analyzer source](https://github.com/drevendev/Scriptorium/blob/9ba8f36440b15fc41374209437048ae2e486d579/scriptorium/metrics.py). Existing v1 downloads, snapshot, and installed pair output remain historical; their versioned replacement is tracked in [#794](https://github.com/drevendev/Scriptorium/issues/794). No new corpus admission or FantLab parity.

**[Klim Samgin: 29-field diagnostic →](https://drevendev.github.io/Scriptorium/klim-samgin.html)** — separately from the 11-edition comparison catalogue, 24 measured fields, 23 numeric comparisons with FantLab and exact JSON from accepted #718. The four-part inferred reconstruction is not a collated print edition or source-matched parity benchmark.

**Current-profile offline pair (opt-in v3):** download the exact [reviewed #817 JSON receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json) as a local file, then run `scriptorium measured-pair anna waves --current-anna-receipt work270306-current-profile-diagnostic.json --format html --output pair-current.html`. JSON, Markdown and CSV also retain the historical and current snapshot identities, both edition profiles and the exact receipt pin. Combine with `--expanded-beketova` if desired; do not combine with `--corrected-profiles` (historical v2). Anna's dash rate is 40.59281699448318 per 1,000 words, not the historical 46.57370488346364; all other observations and missing states remain unchanged. Current same-profile deltas and charts are descriptive only, M2 0/5. Existing default and corrected historical reports remain unchanged; The separate [current interactive v3 panel](https://drevendev.github.io/Scriptorium/#profile-pair-v3) uses the expanded Beketova receipt and the same exact Anna replay, with 29 rows, three chart comparisons and exact JSON. The historical v2 panel remains available.

**Corrected pair profiles (opt-in JSON v2 / standalone HTML / Markdown / CSV):** `scriptorium measured-pair anna beketova --corrected-profiles --format json --output pair-v2.json`. Combine with `--expanded-beketova` for the reviewed complete Beketova receipt. Each side declares its own profile, the report identifies both the original and corrected snapshot blobs, and mixed-profile deltas are omitted conservatively (null), not treated as zeros. Observations and missing statuses are unchanged. For a readable offline report, use `--corrected-profiles --format html --output pair-v2.html`. The two profile versions appear before the exact table; mixed-profile charts and deltas are suppressed, while individual measurements remain visible. Two branch-root static examples reuse the corrected expanded-snapshot renderer: [Anna / Beketova (mixed profiles)](https://drevendev.github.io/Scriptorium/profile-pair-anna-beketova.html) and [Resurrection / Oblomov (same profile)](https://drevendev.github.io/Scriptorium/profile-pair-resurrection-oblomov.html). The separate [interactive corrected v2 panel](https://drevendev.github.io/Scriptorium/#pairs) supports arbitrary pairs of all 11 measured editions, the expanded Beketova receipt, exact JSON and profile-gated charts. For portable text reports, use `scriptorium measured-pair anna beketova --corrected-profiles --format markdown --output pair-v2.md` (Markdown is also the default). The report identifies both snapshots, per-edition profiles and the correction evidence above all 29 exact rows; incompatible deltas remain unavailable. For offline spreadsheets, use `scriptorium measured-pair anna beketova --corrected-profiles --format csv --output pair-v2.csv`. The versioned CSV v2 retains all 29 rows, separate profile JSON per edition, both snapshot identities and correction evidence; mixed-profile deltas are empty, not zero. Import numeric columns as text to preserve precision (UTF-8 BOM / CRLF). Existing v1 JSON, CSV, HTML, Markdown and historical interactive Reader comparisons retain their historical contract. This is a provenance correction, not a new measurement or evidence of FantLab parity.

**Historical translation research preview:** the 1775 Yakov Trusov *Robinson Crusoe* has a reproducible **incomplete** Pages 3–147 diagnostic: 303,882 characters including spaces, 22 numeric metrics and seven unavailable values, each source-bound to 145 pinned Page revisions. [Inspect the Russian-language measured excerpt in Reader](https://drevendev.github.io/Scriptorium/#trusov-excerpt) or [the source-free 29-metric receipt](https://github.com/drevendev/Scriptorium/blob/master/corpus/candidates/diagnostics/defoe-robinson-crusoe-trusov-1775-ru.interior-measured.json) or [download the 29-field source-free CSV](https://drevendev.github.io/Scriptorium/assets/trusov-1775-interior-metrics.csv). Opening Page 2 and final Pages 148–151 are excluded; the synthetic page join and historical rendering are not verified. This frozen interior is **not** a twelfth complete edition, aligned translation comparison, author profile or FantLab parity (M2 0/5); the separate 150-Page diagnostic above does not overwrite it.

**Trusov Page-join sensitivity (source-free, not a rendered book):** Beyond concatenation and paragraph-separator extremes, the reproducible 145-Page diagnostic now compares a **one-space seam** against its retained one-LF baseline. [MediaWiki documents a space as ProofreadPage's default page separator](https://www.mediawiki.org/wiki/Extension:Proofread_Page#Page_separator), but the 2023 Russian Wikisource configuration, page hyphenation and printed joins remain **UNKNOWN**. The versioned report records all 29 alternate metrics/deltas without prose; it cannot certify the opening/ending Pages, corpus admission, translation alignment or FantLab parity.

**Full-body extraction guard (research tooling):** The pinned Trusov projection CLI can now emit a source-free `--full-candidate-output` on the **same** 150-revision fetch. Any unresolved Page blocks *all* full-candidate metrics (`null`, not zero); only an entirely safe synthetic projection can produce separately labelled inferred 29-field measurements. Pages 2 and 148–151 remain unresolved, so the real full narrative is **not measured or admitted**. The blocked report distinguishes exact Page numbers, unresolved non-VAR calls, VAR branch previews (still **not** rendering), and bounded VAR refusal reasons, without retaining source prose. The separately versioned VAR preview now accepts up to 64 logical line breaks in an otherwise plain, length-bounded two-branch call (previously 12); this is a **preview only**, not historical MediaWiki expansion or permission to measure blocked pages. The distinction follows [Wikisource’s VAR documentation](https://ru.wikisource.org/wiki/Шаблон:ВАР/Документация), which documents multiline orthography variants without establishing historical 2023 template identity. This guard does not verify historical rendering, 1775 print identity, rights, translation coverage or FantLab matching. See [the implementation](scriptorium/robinson_trusov_full_candidate.py) and [pinned CI](.github/workflows/robinson-trusov-content.yml).

**Map a private editor's token highlights back to original Unicode positions:** the optional [Python source-span API](docs/LOCAL_ANALYSIS.md#optional-original-coordinate-spans-local-python-api) translates normalized token/sentence offsets into conservative source code-point ranges, marking canonical reordering ambiguous rather than asserting an exact inverse. Existing analysis and Reader results do not change.

**Export private lexical evidence as CSV:** `scriptorium distinctives left.txt right.txt --left-edition edition-A --right-edition edition-B --format csv --output private-contrast.csv` writes a create-only, source-free table with numeric aggregates, units, input hashes and spreadsheet-safe declared labels. Missing observations are `NOT_RUN`, not zero. No text upload or public-release clearance; [method and limits](docs/LEXICAL_CONTRAST.md).

**Private lexical overlap (extension):** `scriptorium distinctives` additionally reports shared, left-only and right-only surface-form counts plus Jaccard type overlap (0–100%). All four offline formats remain source-free; the result is not a corpus admission, author fingerprint or FantLab parity. See [method and limits](docs/LEXICAL_CONTRAST.md).

**Private lexical frequency overlap (extension):** The offline comparison now also measures what percentage of the two empirical token-frequency distributions overlaps. Two texts can share every distinct word form (100% type Jaccard) yet place very different weight on those forms (e.g., 20% token-distribution overlap). This aggregate includes rare forms but never emits them, is marked as an independent `scriptorium-lexical-token-overlap-v1` extension, and remains private/unverified—not FantLab parity or rights clearance. See [method and limits](docs/LEXICAL_CONTRAST.md).

**New private HTML report for lexical contrast:** `scriptorium distinctives left.txt right.txt --left-edition edition-A --right-edition edition-B --format html --output private-contrast.html` generates a readable, printable, accessible **offline** aggregate table with safe edition labels, clear missingness, and no script/network assets or manuscript words. Output is not cleared for publication. The same method/JSON and scientific limits remain unchanged.

**New local lexical contrast (extension preview):** `scriptorium distinctives left.txt right.txt --left-edition edition-A --right-edition edition-B --format markdown` reports only aggregate differences in normalized surface-form frequencies and a Jensen–Shannon divergence. No manuscript text, distinctive words, per-word hashes or raw source strings are emitted. This is for **private offline exploration**, not a real-work Pages comparison yet; metadata and rights are not independently verified and corpus admission remains blocked even above 300,000 characters. Empty, language/translation-lineage mismatches and short-text limitations are explicit. [Full algorithm, examples and privacy rules](docs/LEXICAL_CONTRAST.md). **M2 stays 0/5.**

**Private current tag profiles (extension preview v3):** run `scriptorium tags --bundled-snapshot historical --curation private-tags.json --bundled-current --output private-tags-v3.json` using the installed digest-checked [reviewed #817 Anna receipt](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json). No checkout is needed: select `--bundled-snapshot expanded` for the reviewed 316-row variant, or use `--snapshot PATH` for explicit bytes. Use `--report private-tags-v3.json --bundled-current --format html` (or CSV/JSON) to verify and render the saved report. The explicit `--current-anna-receipt PATH` alternative remains available. The exact receipt is required for v3 replay, and every aggregate is recomputed against the exact current snapshot. Never combine receipt modes or use them with `--corrected-profiles`. No new tags, rights clearance or public release; v1/v2 remain historical.

**Private corrected tag profiles (extension preview v2):** `scriptorium tags --snapshot scriptorium/data/evidence-snapshot.json --curation private-tags.json --corrected-profiles --output private-tag-profiles.json` aggregates only explicitly confirmed, source-/edition-bound editorial tags across 300,000+-character measured works. It records per-work observations, missingness, units and dispersion, and refuses unsupported rights, translator drift, duplicate works and incompatible profiles. The v2 path binds exact reviewed Reader bytes, records the correction evidence and rejects mixed profiles, including historical Anna versus current-profile books. Existing v1 reports remain historical; do not treat their Anna-containing aggregates as compatible. No real tag labels are assumed, source text is not emitted, and public release remains **blocked until independent evidence review**. Replay a saved private JSON with `scriptorium tags --report private-tag-profiles.json --format html --output private-tags.html` (or CSV/JSON) without the original curation or snapshot. [Method and curation contract](docs/TAG_PROFILES.md). FantLab parity remains M2 0/5.

### What works now

**Catalogue result jump:** after the verified Reader snapshot loads, **«К первой найденной книге»** explicitly focuses the first visible book in the current sorted catalogue; the next Tab reaches that book’s existing source/evidence link. Empty results hide the action; filtering never moves focus by itself. Without JavaScript the complete catalogue stays readable.

**Contextual comparison follows the visible order:** when a catalogue filter leaves exactly two compatible, measured books, the suggested comparison uses the left-to-right order shown after sorting (for example, Grin's *Road to Nowhere* before *Running on Waves* when sorted by measured text length). Shared catalogue URLs restore that same comparison direction; signed deltas remain **right minus left**, not an author ranking. No extra measurements or text leave the browser.

**Visible keyboard focus:** the catalogue search and exact-value chart table use a shared focus indicator calibrated for at least 3:1 contrast against both the light catalogue surface and dark chart. Desktop/mobile Chromium acceptance checks the keyboard path and computed focus-ring contrast; this is a presentation/accessibility fix, not a metric or parity change.

**Reader data state:** the first-screen chart explains when interactive controls are ready, still awaiting verification, or unavailable. When the pinned JSON cannot be loaded or verified, a visible **Retry data check** action re-fetches and validates that same source-free snapshot without reloading the page or sending manuscript text. An invalid retry cannot unlock controls; after a valid retry the catalogue, charts and comparisons become interactive. The action is hidden during loading, after success, and without JavaScript. With no JavaScript, the source-backed static chart, exact-value table and direct evidence links remain available; disabled controls never imply that data were successfully loaded. Printing the Reader reveals the chart's exact-value rows and the historical Trusov Page-coverage table even when their on-screen disclosures are collapsed, including with JavaScript disabled; screen behavior remains unchanged. The dark chart's alternating table rows now keep light-on-dark contrast on screen and switch to readable dark-on-light when printed. Each exact-value chart row links to the edition's existing source-backed evidence on GitHub, including without JavaScript; links retain accessible screen and print contrast.

| In the `master` Reader | Verified source-backed scope |
| --- | --- |
| **11 measured Russian-language editions** | 13 catalogue cards; 2 research leads are explicitly **not analyzed** |
| **298 recorded metric fields** | 249 numeric observations; 49 unavailable / NOT_RUN — never converted to zero |
| **11 interactive charts** | Dialogue, sentence rhythm and punctuation (including questions, colons and semicolons per 1,000 words); the two newly available punctuation rates have 10/11 observations (Beketova is unavailable, not zero). Exact-value accessible tables, labels, units, chart links and CSV exports. Each metric shows the measured-edition minimum, median and maximum (missing data excluded, true zero retained); these are descriptive sample summaries, not author scores or FantLab parity. |
| **Book and pair comparisons** | Author/translator attribution, edition hashes, signed **descriptive** chart/table deltas (right minus left; percentage points for percents; nonzero differences below 0.001 visibly bounded instead of rounded to zero), an exact nine-metric no-JavaScript pair-table fallback plus three measured punctuation mini-charts, all 28 Anna Karenina metrics without JavaScript (23 measured, 5 unavailable), accessible tables and exact-value exports |

In the verified pair table, the **Только показатели, измеренные в обеих книгах** checkbox hides rows missing either observation (e.g., 7 shared of 9 for the Beketova comparison), while measured zero remains a number. The live status now reports missing observations separately for the left and right edition (0 left / 2 right for Beketova); the two missing counts can overlap when the same metric is unavailable for both. It changes only the displayed table, not the full nine-field no-JavaScript fallback or source-bound JSON/CSV/Markdown exports; pair links intentionally reopen the complete table.

The catalogue can order all 13 edition cards by Russian title, **author name (then title)**, **measured dialogue share**, or **measured normalized-text length in characters including spaces** (both descending, with missing measurements and unmeasured leads last). Zero is distinct from unavailable; length is not a quality or FantLab parity score. It reorders real page elements so keyboard navigation follows the visual order; without JavaScript the original source-backed catalogue remains readable. Readers can also order by the **number of actually measured metric fields** (descending; research leads last). This is an observed field count, not a completeness percentage, quality rating or FantLab parity claim; the pinned editions intentionally expose different metric subsets. Shared catalogue search links preserve the selected sort order through the allow-listed `catalog_order=title|author|dialogue|length|coverage` parameter; invalid values fall back to the original order. The always-available **Сбросить фильтры и сортировку** action restores all 13 cards even when a filtered list still has results. It shares the same behavior as the empty-state **Show all 13 books** action: restore original DOM/keyboard order, clear catalogue-only URL parameters (`catalog`, `original`, `q`, `catalog_order`) while retaining unrelated comparison links, and return keyboard focus to catalogue search. Both controls appear only after verified JSON loads; without JavaScript the complete source-backed catalogue remains visible.

**Find a metric in an analyzed book:** the 29-field Reader workbench (28 for the pinned Anna edition) accepts several words in any order across the metric's Russian label, stable ID and displayed units. For example, `1000 запятые` and `запятые 1000` show the same observed comma rate; `ё/е` and case differences are ignored. An unmatched combination shows a clear empty state; clearing restores the full source-backed table. This searches **metric metadata locally**, not manuscripts; the static no-JavaScript Anna table and scientific status remain unchanged.

**Find author + translator together:** catalogue search accepts several space-separated words in any order across a book's verified title, author and translator metadata (e.g. `Верн Бекетова` or `Дефо Шишмарева`). All words must match; uppercase, `ё/е` and repeated spaces are normalized. Search is local to the browser; it never searches or uploads book prose. An unmatched combination shows the existing empty state and reset action. Shared search links retain the original query and safe mode/order filters. With validated Reader data loaded, press `/` outside an editable field to focus catalogue search; press `Esc` while typing to clear only the query (status, origin and sort filters remain). The shortcut does not run before validation or without JavaScript.

**Author facet:** after the pinned catalogue validates, Reader generates an **Автор произведения** select from the 13 source-backed author labels (including explicitly unmeasured research leads). It combines with edition status, original language, search, and ordering. The share link encodes an exact allow-listed `author=` name; unknown/spoofed author values restore the all-authors view, and reset drops only catalogue parameters. This is a metadata navigation feature, not author-voice attribution or a new corpus metric. Without JavaScript or verified JSON, the full source-linked catalogue remains visible.

**Compare a filtered pair:** when the validated catalogue shows exactly two *measured* editions with matching metric profiles and a shared observed dialogue rate, Reader offers a contextual link straight to their existing comparison. For example, filter by **Лев Толстой** to compare *Anna Karenina* and *Resurrection*. An unmeasured research lead, missing metric, third card or incompatible profile removes the action; the static catalogue and source links remain. This compares observed Russian editions only, not author identity or FantLab parity.

**Original-language filter:** the Russian Reader can narrow its thirteen edition cards by Russian, English or French **source-language origin** (10 / 2 / 1 cards, including clearly marked unmeasured leads). Combine it with measurement status, translator/title search and sorting; the safe share link uses `original=ru|en|fr`. This does **not** analyze English/French originals or imply a translated-text equivalence. Invalid URL values fall back to all origins; resetting the catalogue clears this facet without discarding unrelated comparison links.

**Interpret private comparisons:** local two-report HTML and Markdown exports now show length-aware interpretation notes before the 29-field table. Short inputs (under 300,000 normalized characters including spaces), empty inputs, and input pairs with at least a 2× length difference receive explicit caveats. Raw word/character/sentence deltas depend on input length; rates remain descriptive and are **not** author fingerprints, statistical confidence estimates, or FantLab parity proof. This does not upload manuscript text or change JSON/CSV schemas.

**One-click book comparisons:** after the pinned 13-book JSON passes validation, each of the 11 measured book cards gains an accessible **Compare with another book** action. It keeps a different currently selected comparison partner (avoiding self-comparison), selects an actually available shared chart metric when necessary, updates the comparison permalink, and focuses the result. Two unmeasured leads never receive comparison actions. Without JavaScript or verified JSON, cards retain their direct source-evidence links; charts remain diagnostic only.

**Copy measured comparisons:** after the pinned Reader snapshot passes validation, the pair view offers a keyboard-accessible **Скопировать ссылку на сравнение** action. It copies only a same-site link to two distinct measured editions and an allow-listed chart metric, never book text or local input. If secure clipboard access is unavailable or denied, the visible permalink remains usable; without JavaScript the static pair example and link remain available. Slow clipboard completion cannot report success or failure for a comparison that has since changed. The chart's copy action has the same protection.

**Share a filtered library:** after the source-free snapshot validates, use **Скопировать ссылку** beside the catalogue permalink to copy selected search, original-language facet, status and sort as a same-site URL. Unsafe Unicode controls and changed/foreign links are rejected; stale clipboard completions cannot confirm a newer query. If copying is denied, the ordinary anchor remains; without JavaScript the catalogue/source links still work.

**Browser acceptance evidence:** the Pages CI also exercises the *actual staged branch-root Reader* in headless Chromium at desktop (1440px) and mobile (390px) widths. It changes books, tests the 7/9 common-metric comparison and real zero/missingness display, checks keyboard skip navigation and all 29 glossary targets, loads the author-evidence page and CSV, then captures screenshots and an A4 print PDF as a seven-day `scriptorium-browser-acceptance` artifact. This is repeatable browser execution, **not** independent inspection of the live GitHub Pages deployment, nor assistive-technology speech verification. A failed interactive or layout assertion blocks the related Pages build; derived source-free data and scientific M2=0/5 claims are unchanged.

**Keyboard and mobile reading:** pressing Tab at the start of the branch-root Reader reveals shortcuts to the catalogue, comparisons and measurement registry. Wide exact-value tables have focusable scroll regions with touch/arrow-key instructions. The source-backed tables remain readable without JavaScript; live mobile/browser visual acceptance is still separate. Deep links from the interactive metric labels now land on one of 29 programmatically focusable, visibly highlighted glossary rows (`tabindex=-1`, not additional Tab stops). This is a structural keyboard improvement; assistive-technology pronunciation and mobile screenshots remain unverified.

Select any measured book in the Reader's measurement registry to see **three other measured editions closest by dialogue share, average sentence length and comma frequency**. The new Scriptorium-neighbors-v1 navigation uses per-field min–max normalization across compatible observed editions and links directly to the existing, source-bound two-book comparison. It is a **relative exploratory distance**, not an author fingerprint, quality score, or FantLab parity result; missing numbers and unmeasured leads never become ranked neighbors. Without JavaScript a clearly labeled starting comparison remains available.

The results include Russian originals and **separately identified translations**, including Alexandra Beketova's *Children of Captain Grant* and Maria Shishmareva's *Robinson Crusoe*. The latter is pinned to Wikisource oldid `5634933`: **572,587 characters including spaces; 24 numeric measurements and 5 NOT_RUN**. See the [source-free measured record](corpus/candidates/diagnostics/defoe-robinson-crusoe-shishmareva-1935-ru.measured.json). An English/French original has **not** been analyzed as a counterpart; cross-language or aligned translator-effect conclusions are **not** available; the separate unaligned edition diagnostic above is descriptive only.

The [translation readiness table](https://drevendev.github.io/Scriptorium/#translations) now distinguishes the **measured 1935 Shishmareva edition** (572,587 characters; 24 numeric fields, five NOT_RUN) from the **full-body-unmeasured 1775 Trusov witness** (150 frozen historical Page revisions, with 145 Pages independently measured only as an incomplete excerpt). It links directly to each retained evidence record and keeps cross-translator comparisons disabled until both literary texts are independently measured. Trusov's French intermediary is a material confounder; no translation-style or FantLab parity is claimed.

### Explore two source-backed author rhythm previews from the CLI

The [public author-rhythm preview](https://drevendev.github.io/Scriptorium/voice/) compares **two measured Russian works by Alexander Grin and two by Leo Tolstoy**, using eight versioned metrics per author. Install the Python package from a checkout, then run `scriptorium voice` from **any working directory**. Its wheel includes the exact pinned **source-free measurement snapshot**, not book text or manuscripts. Inspect the same observations offline as Markdown or reproducible JSON:

```bash
scriptorium voice --format markdown
scriptorium voice --check assets/voice-preview.json
scriptorium voice --format json --output author-rhythm.json
```

The report prints individual book values, word-count-weighted author means and **between-book** population standard deviations. It uses only source-free measurement evidence; it does not read manuscripts, train a classifier, or claim confidence intervals. Two works per author are not enough to establish a stable author fingerprint; M3 remains open and FantLab parity remains **M2 0/5**. Generated files are never overwritten. The bundled source snapshot is checked against its retained Git blob identity on every default run. `--check assets/voice-preview.json` needs that separately supplied reference file (available in a checkout); `--snapshot /path/to/evidence-snapshot.json` explicitly overrides the bundle while retaining source-identity validation. This is **not** a general author profiler for arbitrary private text.

**[See the four-fold failures in the public Reader](https://drevendev.github.io/Scriptorium/voice/#holdout): only 1 of 4 books was closer to its known author.** This is an in-sample exploratory negative result, not external validation or FantLab parity.

**Test whether the differences hold up:** `scriptorium voice --holdout --format markdown` performs four leave-one-book-out folds on the same strictly pinned source-free measurements. Each fold removes one book from both author centroids, then reports a normalized, equally weighted eight-feature distance to the remaining books. On these four selected editions, **only 1/4 held-out books is closer to its labelled author** (three are closer to the other author). This is useful *negative* evidence against calling these eight features a reliable author fingerprint. It is not an independently validated classifier, its distance is not a probability, and the selection is too small to establish generalization. Run `scriptorium voice --holdout --format json` for exact machine-readable folds; `--output` still refuses overwrites. The original `voice` JSON/Markdown contracts remain unchanged. M2 0/5, M3 open.

**Probe which of the eight measurements matters to that fragile result:** `scriptorium voice --ablate --format markdown` repeats the same four leave-one-book-out folds eight times, omitting exactly one feature at a time. The result is **1/4 for seven omissions and 2/4 when question-mark frequency is omitted**; only *Дорога в никуда* changes its nearest author. JSON output (`--format json`) contains the exact seven-feature distances for every book, the omitted metric ID/unit, the preserved pinned data hash, and the scientific boundaries. This is a **sensitivity diagnostic, not a reason to remove question marks or tune a classifier on the same four books**. Validation on genuinely new works/authors is still missing; no FantLab parity or M3 acceptance is claimed. `--ablate` and `--holdout` are mutually exclusive and neither can be combined with `--check`. Reports remain offline and source-text-free; `--output` refuses overwrites.

**[Inspect all eight feature-removal results in the public Reader](https://drevendev.github.io/Scriptorium/voice/#sensitivity)** — accessible counts/diagrams, pinned evidence, reproducibility commands and the warning against selecting features on these same four books. The table does not claim external validation, reliability or FantLab parity.

**Optional third author, versioned source-backed CLI preview:** `scriptorium voice --include-dostoevsky --format markdown` adds **Fyodor Dostoevsky** from two previously measured, separately pinned Russian editions: *The Brothers Karamazov* (1,810,351 characters) and *Humiliated and Insulted* (713,925 characters). The distinct v2 JSON contains three authors and six source-bound works with eight descriptive metrics, book-weighted means and between-book dispersion per author. Generate a reproducible private offline report with `scriptorium voice --include-dostoevsky --format json --output three-authors.json`, and verify with `scriptorium voice --include-dostoevsky --check three-authors.json`. The default v1, public four-book Reader preview, 1/4 holdout and ablation experiments remain **unchanged**; the optional third author is not retrospective external validation of those original experiments. Two books per author cannot establish a reliable fingerprint: **M2 0/5, M3 open**. No manuscripts are fetched or exported.

**[Read the current three-author rhythm comparison (v4) →](https://drevendev.github.io/Scriptorium/voice/current.html)** — six measured Russian originals, eight shared metrics, per-book values and between-book dispersion; a descriptive preview, not authorship attribution or FantLab parity. The branch-root report is byte-checked against the offline renderer; historical comparisons remain available.

**Open a current three-author report directly from the installed Reader:** `scriptorium voice --bundled-current --format html --output voice-v4.html`. No additional receipt download is necessary. JSON and Markdown use the same verified aggregate evidence; use `scriptorium voice --bundled-current --check voice-v4.json` to verify a previously generated JSON report. The explicit receipt path below remains available; do not combine it with `--bundled-current`, historical author selection, holdout or ablation. Six measured editions, three authors, eight metrics per author; descriptive only, M3 open and M2 0/5.

**Compare three authors on compatible current profiles offline (v4):** download the exact [reviewed #817 Anna replay](https://github.com/drevendev/Scriptorium/blob/4125133e17882d7fed02d02c88cf51a2813ed92e/benchmarks/fantlab/work270306-current-profile-diagnostic.json) as raw JSON `anna-replay.json`. Run `scriptorium voice --current-anna-receipt anna-replay.json --format markdown` for six measured Russian originals, eight weighted metrics per author and between-book dispersion. For a standalone browser report, run `scriptorium voice --current-anna-receipt anna-replay.json --format html --output voice-v4.html` and open the saved file locally. It includes a cross-author table, all per-book observations and the three evidence digests; no scripts or remote assets. JSON supports create-only `--output voice-v4.json` and semantic replay with `--check voice-v4.json`; HTML is create-only and the historical modes remain unchanged. The current Tolstoy weighted dash rate is 40.055538 per 1,000 words; the two historical Tolstoy books used incompatible measurement profiles. The other four books' observations are unchanged. No checkout or manuscript needed; current mode cannot be combined with historical selection, holdout or ablation. This is a descriptive preview, not new measurements, independent cross-validation or M3/FantLab acceptance.

**[Compare Grin and Dostoevsky under compatible profiles (v3)](https://drevendev.github.io/Scriptorium/voice/#corrected-voice)** — four frozen Russian originals, eight weighted means and between-work population standard deviations. Run `scriptorium voice --corrected-profiles --format markdown` offline (or `--format json` for exact source/correction identities). Tolstoy's two-work group is omitted because Anna uses metrics-v3 / punctuation-v1 and Resurrection uses metrics-v4 / punctuation-v2. The historical v1/v2 results and holdout diagnostics below retain their original numerical artifacts; do not interpret them as same-profile evidence. No new holdout, M3 acceptance or FantLab parity is claimed.

**[Inspect the six-book, three-author negative result in the public Reader](https://drevendev.github.io/Scriptorium/voice/#holdout-three)** — a separate, source-bound table of all six held-out works and their three numeric distances (2/6 nearer their known author). No JavaScript, manuscript downloads, classifier claim or FantLab parity are involved. The existing four-book Reader experiment remains unchanged. **[Download source-bound six-fold CSV](https://drevendev.github.io/Scriptorium/voice/holdout-three.csv)** (dimensionless distances, known/nearest author, and snapshot Git blob). Regenerate exactly with `scriptorium voice --include-dostoevsky --holdout --format csv`. This is an exploratory in-sample diagnostic, not classifier accuracy.

**[See the three-author nearest-profile matrix](https://drevendev.github.io/Scriptorium/voice/#triad-matrix-title):** a no-JavaScript 3×3 chart of which author's profile was nearest for each of the six already measured Russian books. Of Grin's two books, neither is nearest Grin; Tolstoy and Dostoevsky each have one self-nearest book. Every cell is a source-checked count out of two, with an accessible table and the six exact distances below. This describes within-sample mismatches, **not** classifier accuracy, author-quality ranks or FantLab parity.

**Six-book falsification check (opt-in):** `scriptorium voice --include-dostoevsky --holdout --format markdown` independently removes each book before computing the three remaining author centroids, then compares the eight unchanged features. With six already frozen books, only **2/6** are nearest their known author (4/6 nearer another author; 0 ties). JSON is available using `--format json` or `--output six-book-holdout.json`; the result carries the snapshot Git blob, all six excluded keys, per-author training books, distances and an explicit `scriptorium-author-rhythm-holdout-v2` scientific boundary. The four-book v1 holdout and ablation outputs do not change; ablation remains deliberately unavailable with `--include-dostoevsky` to prevent accidental in-sample feature selection. This diagnostic is **not** a classifier accuracy estimate, independent external validation, or M3/FantLab completion. The holdout now checks that an imported preview's declared word-weight totals and all eight six-decimal weighted means/deviations agree with its per-work measurements and versioned metric profiles; inconsistent previews are rejected. This is an **internal consistency** gate, not cryptographic authentication of imported values or proof of source identity.

**Repeat the six-book stress test with compatible current profiles:** `scriptorium voice --bundled-current --holdout --format markdown` (or `--format json --output current-holdout.json`). The independent six-fold calculation retains the same eight features and all training exclusions, using the exact reviewed Anna replay #817. Only 2/6 are nearest their known author; the nearest other author for Karamazov changes from Grin to Tolstoy by a narrow dimensionless margin (about 0.00002042). This opt-in v3 diagnostic is source-bound, not author identification, independent validation or M3 acceptance; historical v1/v2 outputs remain unchanged. The [current six-book Reader table](https://drevendev.github.io/Scriptorium/voice/#current-holdout) presents the current v3 diagnostic separately. CSV/standalone HTML holdout exports are not offered for this variant.

**[Compare all 15 six-book groupings](https://drevendev.github.io/Scriptorium/voice/#pairing-sensitivity):** six alternative pairings outperform the actual author pairing; three including the actual pairing score equally. Reproduce the fixed-cohort JSON offline with `python -m scriptorium.voice_pairing_diagnostic`. This is a descriptive sensitivity check, not a significance test, classifier validation or new author labels.

**Offline HTML diagnostic:** `scriptorium n-evidence --root . --format html --output native-n.html` writes a create-only, self-contained and printable source-free report with observed counts, conditional POS/bigram/position intervals, native fixture controls, units and provenance. It never reads or embeds a manuscript, and cannot establish noun/cardinal labels or FantLab parity.

**AOT morphology uncertainty for researchers:** `scriptorium n-evidence --root . --format markdown` inspects the retained native `pylem==0.0.18` N-only ambiguity without rerunning the dictionary or reading book prose. It now presents source-bound conditional POS-bigram ranges per **1,000 total word tokens**, sentence-position percentages of **all sentences**, and noun/cardinal ranges as a share of **conditionally defined tokens**; JSON/CSV preserve exact raw bounds and the weaker independent-edge upper bound. Markdown also shows the achievable and looser independent-edge ceilings in **both raw pairs and rates per 1,000 word tokens**, without treating either bound as observed morphology. The retained three-token lexical role controls also show descriptive **N-only percentages** in Markdown/JSON/CSV (3/3 annotated nouns, 2/3 cardinals, 0/3 other); these are not classifier accuracy or population rates. The conditional ranges are hypothetical individual-cell sensitivities, **not** observed noun/cardinal tags or FantLab parity (M2 **0/5**). See the [public N ambiguity tables](n-uncertainty.html), including the annotated-control N-only percentages and exact conditional versus independent-edge limits, and [AOT evidence and units](docs/AOT_PYLEM_COMPATIBILITY.md).

**Two-book native N coverage:** the [source-bound Anna Karenina / Resurrection Reader table](n-uncertainty.html#n-two-work) now distinguishes N-only (20.45% / 23.29%) from mixed N (7.30% / 7.02%) and any-N candidates (27.75% / 30.31%). The any-N cross-work difference is +2.56 percentage points; neither comparison estimates noun/cardinal frequencies, checks FantLab's homonym choice, nor advances M2 (0/5). Both witnesses are independently pinned, and the public page contains only derived counts.

**Measured native control evidence (2026-11-17):** pinned `pylem==0.0.18` [run #44068624527](https://github.com/drevendev/Scriptorium/actions/runs/44068624527) found 3/3 N-free, expected-tag-bearing examples in each supplemental group (A, ADV and V; 9/9 total). The original unrelated controls still have 0/3 **N-only** but 1/3 **N-present** (`A, N`): strict v2 remains **INCONCLUSIVE**. The [public evidence table](n-uncertainty.html#n-survey) distinguishes these results. This is neither production noun/cardinal POS recovery nor FantLab parity.

### Quantify a real FantLab word-count discrepancy (diagnostic only)

**[See the annotated Anna Karenina word-density case study →](word-density.html).** The root Reader now has a no-JavaScript, source-free visual comparison, a labelled exact-value table and an explicit unmatched-edition warning. Its eight published numeric cells are checked in regression tests against `scriptorium word-gap` over frozen evidence; the case study does not turn density proximity into parity.

Run `scriptorium word-gap --root . --format markdown` (or `json` / `csv`) to calculate **word density per 1,000 characters including spaces**, plus a conditional character-length-adjusted word residual, from the already-verified, source-free FantLab benchmark evidence. For the frozen *Anna Karenina* candidate, FantLab reports 253,275 words / 1,692,647 characters versus Scriptorium's 269,358 / 1,705,605: **149.632499 vs 157.925194 words per 1,000 characters**, a signed gap of **+8.292695** and conditional residual **+14,144.062082 words** after proportional length scaling. This is a concrete segmentation/evidence investigation lead, **not** a measured tokenization error or proof of identical input editions. No manuscripts are fetched or exported; unknowns are `NOT_RUN`, M2 remains **0/5**.

### Test word boundaries on the **same** local text

Run `scriptorium word-boundaries manuscript.txt --format markdown` to compare seven explicit word-count policies on the *same normalized, privately held UTF-8 input*. The existing `scriptorium-text-v1` tokenization stays unchanged. Independent probes split internal ASCII hyphens, straight/curly apostrophes, or join Unicode U+2010/U+2011 hyphens; a separate probe merges dotted initialisms (such as `А.Б.`), and another excludes decimal-only tokens. The result gives count deltas and per-1,000-current-word rates; use `--format json --output probe.json` to save a create-only, source-free report. Input is bounded to 32 MiB, refuses symlinks, and is never uploaded. Empty input produces `NOT_RUN` for undefined rates. This is a controlled **inferred diagnostic**, not recovered FantLab tokenization or a way to attribute the Anna gap to one cause. [Earlier frozen Anna word/dash sensitivity](benchmarks/fantlab/work270306-policy-sensitivity.json) already tested numeric-only removal and Unicode hyphen joining; the exact-body replay in [#452](https://github.com/drevendev/Scriptorium/pull/452) now records those independent variants without claiming FantLab semantics. **M2 remains 0/5.**

**[Explore the full-book word-boundary experiment in the Russian Reader →](word-density.html#boundary-experiment).** All seven one-factor counts are shown in an accessible exact table and a common-zero delta chart: 269,358 baseline words; ASCII hyphen split +1,611; curly apostrophe split +46; numeric-only removal −17; three other variants 0. All values come from the [retained pinned 239-revision replay](benchmarks/fantlab/work270306-word-boundaries.json), not a fabricated example. Each change is independent (not additive). The FantLab input edition is **UNKNOWN**, diagnostics remain **DIAGNOSTIC_ONLY**, **M2 0/5**. The root branch site has the case study; deployment/live verification is a separate gate.

**[Compare all seven word-boundary policies across three books →](word-density.html#cross-boundaries).** Anna Karenina, Silver Dove and Hyperboloid use the same normalized-input probe. The public table retains signed word gaps against unmatched FantLab counts, and the chart compares the hyphen-split effect per 1,000 native words. The exact accepted two-book aggregate receipt is downloadable; no source prose, rule selection or M2 promotion.

### Reproduce the pinned full-book boundary experiment

The **existing** frozen Anna Karenina CI replay can run the seven boundary variants
over exactly the **same 239 identity-checked public-domain Wikisource chapter revisions**
as the historical 1,705,605-character diagnostic. The opt-in
`python -m scriptorium.repro_diagnostic --reference benchmarks/fantlab/work270306.json --manifest corpus/candidates/source-edition-traces/tolstoy-anna-karenina-ru.revisions.json --scriptorium-revision LOCAL_SHA --with-boundary-probe --output derived.json`
adds `word_boundary_sensitivity` to the source-free diagnostic; the
[`repro-diagnostic` CI workflow](.github/workflows/repro-diagnostic.yml) also
checks that the prior frozen source digest and three previously measured
word-policy counts have not drifted. **No second fetch** and no prose artifact
is produced. The first verified [CI run #42331164429](https://github.com/drevendev/Scriptorium/actions/runs/42331164429)
replayed all **239 pinned revisions** and produced the
[source-free full-work receipt](benchmarks/fantlab/work270306-word-boundaries.json).
For the frozen 1,705,605-character input, current Scriptorium counted **269,358 words**;
splitting internal ASCII hyphens yields **270,969** (+1,611),
splitting curly apostrophes **269,404** (+46), and excluding numeric-only
tokens **269,341** (−17). Straight-apostrophe splits, Unicode-hyphen joining
and dotted-initialism merging each changed the count by **zero**.
All seven changes are **independent**, not a combined prediction; no variant
accounts for the unmatched FantLab word-count difference. The original
FantLab analyzer-input edition is still UNKNOWN and M2 remains **0/5**.

## Language modules and translations

The Russian module (`ru`) is the initial product priority. Every analyzed literary body has an **analysis language** and an independent **edition identity**. A translated work additionally records the author's original language, a named translator and a specific edition/source family; another translator or translation revision becomes a separate identity, not another spelling of the title. The measured Russian translation of **Дети капитана Гранта** by **А. А. Бекетова** has 11 real derived fields, but no measured French original. The researched translation of **О происхождении видов** by **С. А. Рачинский** has no retained numeric fields, and its English source is not analyzed here. Never place invented English/French numbers into Russian graphs. See [versioned language/translation contract](docs/TRANSLATIONS_AND_LANGUAGE_MODULES.md).

**Current branch-root Reader coverage:** 11 measured Russian-language editions / 13 catalogue entries; the other two are explicitly unmeasured research leads. All 298 recorded fields are source-bound derived observations (249 numeric, 49 unavailable), not FantLab source-matched parity. The stricter FantLab M2 gate remains **0/5**.

## Try your own text

With Python 3.13 or later, from this checkout:

```bash
python -m pip install .
scriptorium analyze manuscript.txt --format html --output report.html
scriptorium analyze manuscript.txt --output analysis.json
scriptorium analyze manuscript.txt --format csv --output metrics.csv
scriptorium analyze manuscript.txt --format markdown --output report.md
```

The standalone HTML report includes a **14-category punctuation-frequency chart** drawn from the same measured values as its exact table. It works without JavaScript; each bar is scaled to the highest available rate **within that one report**, not to a percentage or FantLab score. Zero and unavailable measurements remain distinct; tiny nonzero rates have visible ticks. This is a descriptive visualization, not parity evidence.

Open `report.html` locally, or read `report.md` as a portable, source-free Markdown table
with canonical metric IDs, exact numeric values, profile versions and SHA-256 identities.
Both reports label inferred/extension evidence and preserve unavailable values as unknown;
neither implies FantLab parity. Keep `analysis.json` for reproducible private comparisons.

To **verify a saved JSON report** against its original manuscript locally, without
sending the text or its result to a server:

```bash
scriptorium verify manuscript.txt analysis.json
cat manuscript.txt | scriptorium verify - analysis.json
# Or replay a saved EPUB JSON report using the exact local EPUB archive:
scriptorium verify --epub novel.epub novel-analysis.json
# Also check archive identity when the original provenance sidecar was saved:
scriptorium verify --epub novel.epub novel-analysis.json --provenance novel-identity.json
# Deterministic machine-readable success only (nonzero exit and no JSON on failure):
scriptorium verify manuscript.txt analysis.json --json > verification.json
```

`--json` emits one `scriptorium-local-verification-v1` PASS record after a complete
replay, with `archive_identity` marked `VERIFIED` only when the original EPUB
sidecar was checked. Without `--provenance`, EPUB archive identity is `NOT_CHECKED`;
for TXT it is `NOT_APPLICABLE`. No manuscript content, private paths or saved
revision assertions enter this machine record. A failure exits nonzero with
stderr and **never emits PASS JSON**; do not treat absent output as success.
This record is local computation evidence, not a signed attestation or a
FantLab/rights/edition claim.

A successful verification recomputes all 29 metric rows, source hashes, profiles,
units, missing values and report metadata with the **current** implementation.
It fails on altered text, changed metrics, unsupported report fields or missing
original dictionary configuration. Supply `--dictionary dictionary.txt
--dictionary-profile PROFILE` if the original report used one. Input files are
bounded and symlinks are rejected; error messages do not reveal paths or prose.
For `--epub`, the same bounded in-memory EPUB 2/3 spine extractor replays its
UTF-8 body without writing text to disk. Without the optional `--provenance`
sidecar, **the input hash identifies the extracted body, not the original ZIP**:
different EPUB archives with identical spine text both pass. With the sidecar
from `scriptorium epub --provenance-output`, exact archive SHA-256, extraction
profile, chapter counts and both text digests must also match. Symlinks,
invalid/oversized EPUBs, malformed sidecars and private-path disclosure fail
closed. This checks deterministic replay, **not** a report's claimed Git revision,
legal permission, source-edition match or FantLab parity.
All **29 metric rows** retain their units and algorithm
profiles; unavailable measurements stay unknown. The report has readable metric names,
a four-value overview, exact numeric values and keyboard-accessible tables. JSON and
CSV include source digests, not manuscript content. Choose a new output filename for
each run: existing files are never overwritten.

No runtime dependencies, account, server or telemetry are required. Installation may
fetch build tools; see [offline wheel installation](docs/READER_PREVIEW.md).
`python -m scriptorium` exposes the same commands from a checkout.

## Analyze an unencrypted EPUB locally

Import an EPUB 2/3 with a standard XHTML reading-order spine without uploading
the book or writing its extracted chapters to disk:

```bash
scriptorium epub book.epub --output analysis.json --provenance-output epub-identity.json
scriptorium epub book.epub --format html --output analysis.html
scriptorium epub book.epub --format csv --output metrics.csv
scriptorium epub book.epub --format markdown --output analysis.md
# Optional local vocabulary dictionary; both options are required together:
scriptorium epub book.epub --dictionary dictionary.txt --dictionary-profile local-v1 --output dictionary-analysis.json --provenance-output dictionary-identity.json
scriptorium verify --epub book.epub dictionary-analysis.json --dictionary dictionary.txt --dictionary-profile local-v1 --provenance dictionary-identity.json
```

The regular Reader **29-metric** reports use the same evidence and profile labels as
TXT analysis. An optional UTF-8 dictionary (one word per line, up to 8 MiB) uses
exactly the TXT vocabulary engine and records its normalized set digest and profile
in the analysis report. Verify with the same normalized dictionary set/profile;
without a dictionary the five dependent fields remain unavailable. This is not
FantLab's established dictionary. Markdown is a portable source-free table; retain
a JSON report for `scriptorium compare`.
The separate source-free receipt records the **archive**, **extracted UTF-8
body** and **engine-normalized text** SHA-256 identities plus the versioned
extraction profile. EPUB reading order follows OPF spine order; unsupported
encrypted, malformed, unsafe or image-only books fail closed. No DRM bypass,
external network resources or embedded scripts are processed. This local
EPUB text projection is **not** FantLab edition/input parity or corpus admission.
[EPUB formats, safety limits and reproducibility](docs/PRIVATE_EPUB.md).

## Analyze a private batch (POSIX preview)

Select up to 16 UTF-8 manuscripts explicitly in a JSON manifest, then generate
source-free per-work reports and an HTML/JSON/CSV index locally:

```bash
printf '%s\n' '{"schema_version":"scriptorium-private-batch-manifest-v1","files":["first.txt","second.txt"]}' > manifest.json
scriptorium batch manifest.json --output-dir private-results
```

The manifest paths are relative to its directory. No implicit crawling, uploads,
overwrites or source-text publication. Failed items are marked unavailable,
never assigned zero metrics. Re-running an unchanged batch reuses identical
outputs; conflicting files fail closed. Use a private POSIX filesystem:
directory-relative no-follow operations are required. This workflow does not
admit works to the corpus or establish FantLab parity.
[Batch use, limits and exit codes](docs/PRIVATE_BATCH.md).

## Compare your own analyses

```bash
scriptorium analyze second-manuscript.txt --output second-analysis.json
scriptorium compare analysis.json second-analysis.json --output comparison.html
scriptorium compare analysis.json second-analysis.json --format json --output comparison.json
scriptorium compare analysis.json second-analysis.json --format csv --output comparison.csv
scriptorium compare analysis.json second-analysis.json --format markdown --output comparison.md
# Or directly compare two private UTF-8 manuscripts without intermediate JSON:
scriptorium compare --texts first-manuscript.txt second-manuscript.txt --format markdown --output direct-comparison.md
# Or compare two private unencrypted EPUB editions without intermediate JSON:
scriptorium compare --epubs translation-a.epub translation-b.epub --format markdown --output translations.md
# Optional shared dictionary for two raw inputs:
scriptorium compare --epubs translation-a.epub translation-b.epub --dictionary dictionary.txt --dictionary-profile local-v1 --format markdown --output vocabulary.md
# Or mix local TXT, EPUB and existing analysis JSON inputs explicitly:
scriptorium compare draft.txt edition.epub --left-kind text --right-kind epub --output mixed.html
scriptorium compare edition.epub analysis.json --left-kind epub --right-kind json --format markdown --output mixed.md
```

The `--texts` path runs the same local deterministic analyzer on both manuscripts
and compares their 29 measurements without uploading text; each input is bounded
to 32 MiB. Its source-free output is byte-identical to the two-JSON-report path
for the same input bytes and profiles. Unlike imported JSON, the hashes are
computed from the actual selected local files; no edition identity or FantLab
parity is established (M2 0/5).

Imported analysis JSON is treated as an **untrusted declaration**, not a
replayed measurement: the comparison validator checks obligatory counts,
derived punctuation rates and the aggregate budget of disjoint word tokens
plus punctuation events against the stated normalized character count. For
dictionary-backed vocabulary, a rolling UASZ window also cannot claim more
distinct dictionary lexemes than the document's entire active dictionary
vocabulary, even when the external lexicon contains more words.
A self-consistent-looking forged rate cannot claim more events than the
declared text could contain. These checks reject contradictions; they do
not authenticate the declared source SHA-256 or prove FantLab compatibility.
Private `compare --format markdown|html` reports now expose both each metric's
compatibility classification and its actual definition-evidence label; neither
is a claim of reproduced FantLab behavior. CSV/JSON retain those fields.

The `--epubs` mode uses the same bounded EPUB 2/3 XHTML-spine extractor and
29-metric analyzer as the separate `scriptorium epub` command; all four export
formats match separately analyzing each EPUB as JSON with the same settings
and comparing the two reports. Optional paired `--dictionary` and
`--dictionary-profile` apply the same bounded UTF-8 dictionary to both raw
inputs (TXT, EPUB, or a mixed TXT/EPUB pair). Dictionary options are refused
when either input is saved JSON: analyze separately to choose distinct dictionary
identities or compare existing reports. Without the options, default bytes are
unchanged. A shared dictionary is not evidence of FantLab dictionary identity.
No extracted prose or intermediate JSON is written. Comparison source hashes
identify **extracted UTF-8 bodies, not EPUB archive bytes**; use
`scriptorium epub --provenance-output` for archive/body identities. Encryption,
DRM bypass, guessed translator/edition identities and FantLab parity are excluded.

For different source types, give **both** `--left-kind` and `--right-kind`
(`text`, `epub`, `json`); legacy `--texts` and `--epubs` keep working
for same-type pairs. Types are never inferred from filenames. The mixed
comparison uses the same bounded local readers, 29 metrics, extracted-body
SHA-256 for EPUB and create-only source-free reports; it does not establish
translator/edition identity or FantLab parity.

Use `comparison.md` for a portable Markdown table with complete provenance,
29 metric comparisons, unknown/incompatible statuses and the unchanged scientific caveat.

Open `comparison.html` for the same 29 measurements, plus a no-JavaScript
**14-category punctuation comparison chart**: both reports share one scale for
rates per 1,000 words, with exact values and signed differences beside every pair.
Method-incompatible/missing rates never become false zero bars; the complete
accessible table remains available, alongside source identities and exact **right minus left** differences. Percentage differences use percentage points.
Unknown measurements do not become zero; different methods or dictionaries are labelled
incomparable where applicable. JSON decimal observations and their differences retain
precision. Contradictory counts, means, punctuation rates and same-text results are rejected.
Imported JSON and hashes are declarations, not authenticated proof: rerun the analyzer
on the original bytes to verify them. [Comparison contract and examples](docs/PRIVATE_COMPARISON.md).

## Compare in your browser (private beta)

Build the canonical site with `scriptorium site --repo-root . --output build/site`
and open `build/site/compare/index.html`, or use the **Compare private reports**
action in the generated homepage. Select two local `scriptorium analyze` JSON
reports; no manuscripts or report bytes are uploaded. Inspect all 29 measurements,
incomparable/missing reasons, exact decimal right-minus-left differences, and
download source-free JSON/CSV. The browser validates the same versioned report
contract as the installed Python Reader and rejects duplicate keys, integer
lexeme spoofs, impossible counts, nonfinite values and changed units. Browser
support requires JavaScript; the offline `scriptorium compare` CLI always works.
[Browser validation and limitations](docs/PRIVATE_COMPARISON.md).

This is a **local build capability**, not a live GitHub Pages deployment. No private
manuscripts are included; imported report hashes are unauthenticated declarations.
Scientific/FantLab parity remains unverified (M2 0/5).

## Open a real literary result

The repository contains a source-free, historical full-work diagnostic for
**Anna Karenina**: **28 expected/actual/delta rows**, with 23 numeric results and five
unavailable values. No novel download is needed:

```bash
scriptorium diagnostic benchmarks/fantlab/work270306-wikisource-diagnostic.json \
  --title "Anna Karenina — full-work diagnostic" --output anna-report.html
scriptorium site --repo-root . --output build/site
```

Open `anna-report.html` or `build/site/index.html`. The canonical site retains the five
earlier evidence/report routes and the Reader 0.3 two-book comparison route.
**A successful local build is not a live GitHub Pages deployment.** The Pages activation
interlock is unchanged; this preview does not enable publishing by itself. Atomic site
replacement currently requires Linux `renameat2`; unsupported platforms fail without
deleting the previous build. Private text analysis and comparison are separate capabilities.

## Compare two already-analyzed books

No manuscript download or morphology setup is needed for the frozen **Running on Waves**
and **Children of Captain Grant — Beketova translation** comparison:

```bash
mkdir -p build
python -m scriptorium.full_work_gallery --repo-root . --format html > build/full-work-gallery.html
python -m scriptorium.full_work_gallery --repo-root . --format csv > build/full-work-evidence.csv
```

Open `build/full-work-gallery.html` for ten exact measurements and seven row-wise charts.
These are Scriptorium-side results, not FantLab parity or author-style scores. The pinned
canonical site route is `build/site/works/two-full-work-differences/index.html`, with
`measurements.json` and `measurements.csv` downloads. Navigation and export links have
44-pixel minimum touch targets; visible focus and reduced-motion styles are retained.
Newly approved replacement evidence must declare compatible source units before display;
legacy Grin diagnostics are not assigned invented source-unit fields.
Building this route does not prove GitHub Pages is deployed. Shell redirection replaces
its destination; use new filenames to keep older exports. [Method and limits](docs/FULL_WORK_GALLERY.md).

## Inspect FantLab reproduction readiness

Inspect **five frozen public literary sources** and the distance between their
character counts and the *displayed* FantLab counts, without downloading books:

~~~bash
python -m scriptorium.benchmark_readiness --root . --format markdown
python -m scriptorium.benchmark_readiness --root . --format json --output readiness.json
~~~

Each source-free report includes source rights/edition evidence, immutable body
hashes, dated FantLab references and explicit source-matching status. Differences
are **diagnostic only**: FantLab's analyzer-input identities remain unknown
and **M2 stays 0/5**. This character-count readiness command labels other
metrics NOT_RUN **in this view only**; it does not erase existing, independently
validated field-level observations in the metric matrix below.
[Readiness methodology, CSV and limitations](docs/BENCHMARK_READINESS.md).

To inspect **actual retained per-metric differences** rather than character counts alone,
run `python -m scriptorium.benchmark_metric_matrix --root . --format markdown`.
The Markdown summary now separates locally measured fields, retained FantLab
reference values and numeric pairs; individual missing reference values say
**UNKNOWN**, not **NOT_RUN**. CSV keeps its existing numeric cells and adds
`reference_availability` / `actual_availability` labels so an absent public
reference cannot be mistaken for a failed local measurement. Numeric pairs
remain source-unmatched diagnostics, not evidence of parity. The CSV
`parity_blockers` column and Markdown per-field blocker labels now show exactly
which source, reference, local or displayed-rounding evidence is still missing;
they do not change JSON v1 or count as M2 parity.
The source-free matrix validates **171 field-level diagnostic/extension rows**:
142 across the five core works (**five works with retained measurements**),
plus 29 *Resurrection* rows as a sixth, separately pinned source-unmatched
diagnostic. All **five** frozen works have field observations; none has an
established FantLab analyzer-input identity. *Anna Karenina* has 28 rows
(23 numeric, five without actuals), *Running on Waves* has 27
(23 numeric, four NOT_RUN), while *The Silver Dove*, *The Brothers Karamazov*
and *The Hyperboloid of Engineer Garin* each have 29 rows (24 numeric,
five dictionary-dependent NOT_RUN). Among these five core works, 118
actual values are measured and 24 remain unavailable. The Hyperboloid
rows reuse the already SHA-pinned, successful CI receipt and verified
499,066-character source body; its unmatched-reference differences are
+3,527 characters and +2,795 words, **not** a FantLab parity result.
The supplemental *Resurrection* contributes 29 fields (24 measured, five
NOT_RUN), with two retained FantLab counts and unmatched differences
+9,591 characters and +9,672 words. In total, the six diagnostics have
142 measured fields and 29 unavailable actuals. 
Other reference values and exact input identity remain
UNKNOWN; none establishes FantLab parity. Anna's historical rows include 4/4 general, 4/4 dialogue,
14/14 punctuation and 1/6 vocabulary measurements; its other five vocabulary
actuals are two NOT_RUN and three unresolved.

The generated evidence Reader displays all 29 Silver Dove, 29 Brothers Karamazov and 29 supplemental Resurrection fields in accessible static tables, and links to the existing independently validated 29-row Hyperboloid detail route,
including separate unknown FantLab references and an explicit extension marker.
It also labels metric units and percentage-point differences, and offers
**independent search/filter controls for both books** by metric name/ID,
family and availability. Tables and source-free JSON/CSV remain available
without JavaScript and in print. A separate **20-row side-by-side comparison**
shows only shared measured word/sentence lengths, punctuation rates and dialogue
percentages (Running on Waves minus Anna Karenina, percentage differences in
percentage points). Unlike total characters or vocabulary counts, these carry
explicit per-unit denominators, but remain **descriptive, source-unmatched
Scriptorium candidates**, not author-style or FantLab-parity evidence.
Neither retained work is source-matched to FantLab's analyzer input, displayed
rounding is unproven, and **M2 stays 0/5**.
Build the site with `scriptorium site --repo-root . --output build/site` and open
`build/site/evidence/fantlab/index.html` to browse the same verified five-work readiness evidence plus the separately labelled Resurrection diagnostic
and download its source-free JSON/CSV. The same page now also shows each
frozen work's character count, signed diagnostic difference from FantLab's
displayed count and source/edition/rights link. It also shows **signed
relative drift** as (frozen minus FantLab displayed) divided by FantLab
displayed, expressed in percent and rounded to two decimal places.
This display-only diagnostic is not a parity score and does not alter JSON/CSV.
These counts do not establish FantLab analyzer-input identity. The evidence page
also offers **source provenance JSON/CSV** downloads generated from the same
five validated readiness witnesses as the visible work table. The JSON contains
raw and normalized SHA-256 digests, reference dates and legal/source metadata;
the CSV retains raw digests and reference dates. No manuscript text is included.
The homepage links to this route.
This is a
**locally built** page, not a confirmed live GitHub Pages deployment.
[Field-level matrix and evidence checks](docs/BENCHMARK_METRIC_MATRIX.md).


To join a separately generated **source-free POS artifact from the same normalized
text** into a FantLab benchmark, add `--pos-metrics pos.json` to the
`python -m scriptorium.benchmark --reference ... --text ... --scriptorium-revision ...`
command. This adds **40 explicitly unresolved/diagnostic POS rows**, including
17 visible category counts and percentages, but never claims POS parity.
Unmatched text digests, profiles or inconsistent 17×17/20×17 structures are
rejected. The work488 FantLab category counts are not a simple partition of
defined words, and service-word actuals remain unknown.
[POS benchmark usage and evidence boundaries](docs/BENCHMARKING.md).

## What the results mean

FantLab-shaped metrics are **inferred compatibility candidates**, not demonstrated
parity. Scriptorium-only features are **extensions**. The historical Anna diagnostic
has no established identity match to FantLab's input text. **M2 remains 0/5**; none of
M1–M5 is declared complete by this preview. The AOT-lineage morphology target and
field-by-field parity criteria remain unchanged.

Texts shorter than 300,000 characters including spaces are valid inputs with explicit
representativeness limits. That length is a corpus-admission floor, not a guarantee of
quality; legal provenance and source identity require separate evidence. Source books,
private manuscripts and dictionary contents are not included in reports or uploaded.
Hashes can identify known works; share derived reports deliberately.

## Safety and reproducibility

The CLI bounds manuscripts to 32 MiB and dictionaries and comparison reports to 8 MiB
per file, rejects special files and symlinks, and uses a create-only atomic writer.
Operational errors do not echo private paths or source text. CSV neutralizes formula-like
**text** while preserving numeric cells; spreadsheet import/save behavior is not universally guaranteed.

```bash
python -m unittest discover -s tests -v
python -m pip wheel --no-deps . --wheel-dir dist
```

The Reader workflow runs the complete canonical suite, builds a full wheel and tests it
outside the checkout: actual manuscript analysis/comparison, HTML/JSON/CSV, historical
report, safe failures and deterministic source-free gallery/site. No analyzer stubs are
used in the private-comparison acceptance. Package, project and CLI versions must agree.
The full Python public API, morphology modules, benchmark data and corpus records remain
in place. No external package-registry release is performed by CI.

Site locks are persistent regular files whose kernel locks are released on process death.
Do not delete a lock file while a publisher could be using it. Legacy directory locks
from an interrupted older preview fail closed and are not automatically deleted.

## Documentation

[Reader installation and commands](docs/READER_PREVIEW.md) ·
[Local analysis and dictionaries](docs/LOCAL_ANALYSIS.md) ·
[Private comparison](docs/PRIVATE_COMPARISON.md) ·
[Private batch](docs/PRIVATE_BATCH.md) ·
[Frozen diagnostic methodology](docs/FROZEN_DIAGNOSTIC_REPORT.md) ·
[Five-work benchmark readiness](docs/BENCHMARK_READINESS.md) ·
[Canonical site and publication boundary](docs/FULL_WORK_SITE_REPORT.md) ·
[Roadmap and repository assessment](project/ROADMAP.md)

The detailed [Research and evidence index](RESEARCH_INDEX.md) retains project history,
corpus investigations and original reference links. Private EPUB and batch Reader
capabilities have been integrated into the repository; their inputs remain local.
The browser comparison is merged into master as a local-build capability;
public deployment remains unverified and separately gated. Code/data licensing and Pages activation retain separate gates (#284/#285).

Reader FantLab evidence now includes an offline-only metric explorer (label/ID, family and measurement availability) with a complete no-JavaScript/print table. Scientific source-match and parity status remain unchanged; see [benchmark evidence](docs/BENCHMARK_METRIC_MATRIX.md).

