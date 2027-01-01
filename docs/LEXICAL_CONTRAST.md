# Local lexical contrast · source-free extension v1

Status: **private, executable Scriptorium extension** (#562), not FantLab reproduction, a rights clearance, corpus admission, or author attribution.

The `scriptorium distinctives` command compares two **local UTF-8 texts or unencrypted EPUB books** without network access. It returns only numeric aggregates, declared edition/language/translation identities, normalized text digests, exact counts and methodology. It does **not** return word forms, top words, source excerpts, rare-word hashes or per-word frequencies. Input files are never added to the repository or Pages. This is deliberately separate from the 29 compatibility metrics and the existing Reader comparison.

## Try offline

```console
scriptorium distinctives left.txt right.txt \
  --left-edition edition-A --right-edition edition-B \
  --format markdown
scriptorium distinctives left.txt right.txt \
  --left-edition edition-A --right-edition edition-B \
  --format json --output private-contrast.json
```

## Compare EPUB directly, including mixed TXT/EPUB pairs

```console
scriptorium distinctives original.epub revision.txt \
  --left-kind epub --right-kind text \
  --left-edition edition-A --right-edition edition-B --format html
```

Declare both source kinds together (`text` or `epub`); use `epub` on both
sides to compare two books. With neither flag, both inputs remain UTF-8 text,
regardless of their filenames. The existing bounded EPUB XHTML-spine extractor
runs entirely locally in memory and rejects invalid or unsupported archives.
No extracted intermediate file is written. Reports retain the same normalized
**extracted-body** identity and exact aggregate values as comparing the
equivalent extracted UTF-8 texts, not a hash of the EPUB archive. To verify an
archive's extraction provenance separately, use the existing `scriptorium epub`
command. Use the same source-kind flags for source-based `--check`; saved
`--report` replay rejects these flags. No new profile, rights or corpus status
is implied.

## Verify a saved private rendering

```console
scriptorium distinctives left.txt right.txt \
  --left-edition edition-A --right-edition edition-B \
  --format json --check private-contrast.json
scriptorium distinctives --report private-contrast.json --format html --check private-contrast.html
```

With local sources, `--check` recomputes the full aggregate using the same
identity flags and compares exact UTF-8 bytes. With `--report`, it validates
and renders the saved JSON instead; this checks rendering consistency, not
whether the source manuscript or declared metadata is authentic. Use the same
format and options as the original export. All four formats are supported.
Success is silent (exit 0); changed bytes, missing/nonregular/symlink targets,
and incompatible arguments fail (exit 2). The target is never created or
modified. `--check` and `--output` are mutually exclusive. No change to
historical report schemas, numerical definitions, corpus eligibility or rights.

## Re-render an existing private report (no manuscript needed)

After creating `private-contrast.json` above, make an accessible offline HTML,
CSV or Markdown view **without reopening either source text**:

```console
scriptorium distinctives --report private-contrast.json \
  --format html --output private-contrast.html
scriptorium distinctives --report private-contrast.json --format csv
```

The replay accepts only a bounded regular UTF-8 JSON file. It rejects duplicate
JSON keys, NaN/Infinity, unexpected source-bearing fields, contradictory
counts/metadata, and incompatible profiles through the same strict source-free
renderer validation as a freshly analyzed report. Source files/edition flags
cannot be mixed with `--report`; outputs remain create-only. The saved JSON
contains normalized input SHA-256 hashes and user-declared metadata, **not**
word forms or manuscript text. Replay verifies artifact structure and internal
consistency, not independently verified edition rights, source identity or
FantLab parity. Replay also checks pooled occurrence feasibility from the
two witnesses: the pooled union must agree with the possible shared type count,
each eligible form needs at least five tokens, each excluded rare form needs
at least one (two if shared), and an all-rare pool cannot average more than
four occurrences per form. Disjoint nonempty type sets require exactly one
bit of divergence and, when present, zero token-distribution overlap. These
necessary checks also apply to historical pre-overlap v1 reports. Dominant-token
shares must also equal the six-decimal rounded percentage of an integer token
count using their own witness denominator. These checks do not
authenticate the underlying distributions. Keep the report private unless
separately cleared for release.

For a spreadsheet-friendly **source-free, create-only CSV** (fixed four-column
`section,field,value,unit` rows; no words or word-level hashes):

```console
scriptorium distinctives left.txt right.txt \
  --left-edition edition-A --right-edition edition-B \
  --format csv --output private-contrast.csv
```

This local CSV includes normalized source digests, declared edition and translator
metadata, explicit units, method/profile evidence, and aggregate observations. A missing
aggregate is `NOT_RUN`, never numeric zero; optional unknown metadata are `UNKNOWN`.
Potential spreadsheet formulas in untrusted text labels are prefixed with an apostrophe;
CSV quoting alone is not a formula defense. **Never publish** private comparisons on
Pages without independent rights and provenance review. CSV adds an output format,
not a new FantLab compatibility profile or clearance.

To produce a **readable standalone local HTML report** (no scripts, remote fonts, images, network calls or source words):

```console
scriptorium distinctives left.txt right.txt \
  --left-edition edition-A --right-edition edition-B \
  --format html --output private-contrast.html
```

The HTML has accessible labelled tables for numerical aggregates and declared edition identities, mobile horizontal scrolling, print styling and a restrictive Content Security Policy. All user-provided edition/translator metadata are escaped; the result explicitly distinguishes unavailable aggregates from measured zero and shows short/unequal-length warnings. JSON, HTML and Markdown replays now also fail closed on malformed or spoofed aggregate numbers, profile tags, witness fields and contradictory token warnings, using the same CSV validation contract before rendering. JSON additionally rejects undeclared top-level and witness keys, so stored reports cannot smuggle source excerpts into otherwise source-free exports. Previously valid pre-overlap v1 reports remain readable with unchanged JSON serialization; validation is not independent rights verification. The HTML is **private** and must not be published on Pages without independent source/rights review. It contains normalized SHA-256 digests of complete inputs for local replay, but no form-level hashes or manuscript words.

Both `--output` examples **create new** private artifacts; existing files are never overwritten. There is no `--publish` option. Names supplied on the command line are **unverified claims**. Filenames and manuscript content do not appear in the output. Files have the same bounded regular-file and UTF-8 restrictions as local analysis.

For a translation-pair hypothesis, explicitly declare the distinct editions and their common original:

```console
scriptorium distinctives left.txt right.txt \
  --left-edition translation-1900 --right-edition translation-1950 \
  --left-original source-work-A --right-original source-work-A \
  --left-translator "Translator A" --right-translator "Translator B" \
  --translation-pair
```

A missing or different original-work ID in translation-pair mode yields `INCOMPARABLE_TRANSLATION_LINEAGE`, with **null** aggregate fields; differing declared languages yield `INCOMPARABLE_LANGUAGE`. These checks prevent a falsely labeled translation comparison, but cannot authenticate the user-supplied lineage. The two translations must have **distinct edition IDs**, even if their normalized text happens to match. Reusing one edition ID for both sides is allowed only for a self-comparison with the same normalized bytes, declared language, original-work ID and translator; contradictory declarations are rejected instead of producing misleading numeric evidence. General, non-translation comparisons need not share an original.


## Frequency bands (separate private extension)

`scriptorium lexical-frequency left.txt right.txt --format markdown` compares
normalized surface-form occurrence bands 1, 2, 3–5, 6–10 and 11+ in each input.
Use `--format json --output private-frequency.json` for machine-readable counts;
use the same input/options with `--check private-frequency.json` for exact
read-only replay. Both explicit source-kind flags (`--left-kind text|epub` and
`--right-kind text|epub`) enable mixed or same-kind local input. No network or
external dictionary is used.

The separate `scriptorium-lexical-frequency-bands-v1` profile returns counts
of types and tokens in each band and two six-decimal percentages: types divided
by all distinct forms in that witness, and tokens divided by all word tokens in
that witness. Each band is disjoint; counts reconcile exactly to totals.
Independently rounded shares may sum to slightly above or below 100%.
No-token inputs have zero counts and null shares (NOT_RUN_EMPTY), not a
measured zero percentage. A form observed once is a hapax under this profile,
not necessarily a dictionary lemma. The band assignment is length-dependent;
do not infer an author's style or compare as if text lengths were matched.
Use equal-token lexical richness separately for size-controlled description.

Reports retain normalized whole-body digests, the existing normalization and
vocabulary profile IDs and the 300,000-character length flag. They contain no
word forms, form hashes, source passages or individual frequency records.
They are private, not a publication grant; aggregate counts themselves may
still be sensitive. No changes to existing metrics, artifact schemas, source
qualification, M2 or public Pages are implied.

## Fixed, inspectable method

- Profile: `scriptorium-lexical-aggregate-contrast-v1`; artifact: `scriptorium-private-lexical-contrast-v1`.
- Scriptorium `scriptorium-text-v1` normalization (CRLF/CR to LF, Unicode NFC) and `scriptorium-vocabulary-v1` word tokens followed by NFC + `casefold`. The comparison uses **surface forms**, not lemmas, and does **not** merge `е` and `ё`. The FantLab lexeme/dictionary identity is unknown.
- Each form's unsmoothed denominator is **all word tokens in its own text**. The pooled type union is used for both smoothed dominance denominators. There is no external dictionary; dependency is explicitly `null`.
- Only types with at least **five occurrences pooled across both texts** contribute to dominant-form counts. Excluded rare forms still contribute to the empirical distribution-divergence value; their word identities never leave the process.
- The additive `scriptorium-lexical-type-overlap-v1` extension counts exact **shared**, **left-only**, and **right-only** distinct casefolded surface forms, including types below the five-occurrence dominance threshold. Type Jaccard similarity is `100 × shared / (shared + left-only + right-only)`, reported as a percentage rounded to six places, **not a statistical significance/confidence score**. Neither forms nor per-form hashes are serialized. A true 0% means disjoint nonempty type sets; empty or incomparable inputs return `NOT_RUN`, never 0. All four local formats show these observations. Historical pre-overlap v1 aggregates remain CSV/HTML/Markdown-readable.
- The additive `scriptorium-lexical-token-overlap-v1` extension measures **token-distribution overlap**, `100 × Σ min(count_left / tokens_left, count_right / tokens_right)`, over every pooled casefolded surface form, including rare ones. This unsmoothed probability-mass intersection ranges from 0% (no shared observed forms) to 100% (identical observed relative frequencies), rounded to six places. Two texts with the same two types can have 100% type Jaccard but only 20% token overlap if their 9:1 and 1:9 frequencies are reversed. It is a descriptive token-frequency comparison, not a similarity confidence score, plagiarism metric or author fingerprint. Empty/incomparable input stays `NOT_RUN`; historical v1 reports without this additive field remain readable in all table outputs.
- The descriptive dominance decision is based on Jeffreys pseudocount `0.5` per type on each side: `p_left=(count_left+0.5)/(tokens_left+0.5*pooled_types)`, likewise for right. A left-dominant type has `p_left/p_right >= 2`; a right-dominant type has the inverse at least 2. Other eligible types are balanced. Counts are **types**. Per-side token shares are fractions of all **tokens** on that side that belong to forms dominant on that same side.
- Jensen–Shannon divergence is `(KL(P||M)+KL(Q||M))/2`, where `P` and `Q` are **unsmoothed** observed relative frequencies, `M=(P+Q)/2`, logs are base two. It lies in [0, 1] bits and is rounded to six decimal places. The sorted union and `math.fsum` make reductions deterministic. A zero divergence means identical observed lexical **distributions**, not necessarily identical texts. The smoothing prior affects dominance only, not divergence.
- An empty/no-token input gives `NOT_RUN_EMPTY` and `aggregate: null`, not a fictitious zero contrast. Identical normalized bytes give `IDENTICAL_NORMALIZED_TEXT` and zero divergence. Different source strings can have the same case-folded distributions, also yielding zero divergence.
- Normalized character counts include spaces; the existing `length_ratio_max_over_min` and `length_imbalance_warning` continue to flag **character** lengths at least 2:1.
- The additive `word_token_ratio_max_over_min` and `word_token_imbalance_warning` independently compare **word-token counts**, the actual frequency denominators, at the same 2:1 threshold. A character-balanced pair can still have twice as many words on one side. The ratio is `null` in JSON and `UNKNOWN` in CSV/HTML/Markdown when either input has no words; no missing observation becomes zero. All four local formats expose the token ratio or caution. Older v1 artifacts lacking these additive fields remain CSV-readable.
- Texts below **300,000 characters including spaces** are valid **local, nonrepresentative** previews only.

## Rights and evidence boundary

Every local artifact has `corpus_admission: NOT_VERIFIED`, `public_release_ready: false` and `metadata_verified: false` even if both files exceed 300,000 characters. The caller cannot turn local analysis into public corpus admission by supplying flags, titles or translator labels. A future publicly presented comparison needs independently established lawful source rights, frozen edition/source/translator identity, replayable versioned analysis, and privacy review. In the current Reader, 11 complete measured editions and two research leads must not be retroactively called lexical-contrast results: the existing 29-field derived snapshots do **not** contain the token distributions needed here.

Type overlap is an unweighted surface-form presence comparison: a frequent word and a one-off rare form each count as one type. It complements, but must not be confused with, token-frequency Jensen–Shannon divergence or the five-occurrence dominance threshold. Sharing an aggregate report does **not** imply permission to publish its source text or add it to the corpus.

This extension is descriptive, highly sensitive to length, orthography, vocabulary topic, editions, translations and normalization. It does not produce significance tests, author voice/fingerprint claims, semantic tags, FantLab unpublished scores or M2 parity (**0/5**). No licensed manuscript or private original should be uploaded merely to run or share this extension.

## Frozen two-book experiment (candidate, not published)

The dedicated `python -m scriptorium.grin_lexical_pair` runner replays **two already
frozen, public-domain Russian original works** by Alexander Grin: *Road to Nowhere*
(az.lib-derived Wikisource oldid 5585836, 442,656 characters, SHA-256
`e33a28b8dcdb3ac339147c6587b27c182dd910784122b367db41bc93dfc2dbee`)
and *Running on Waves* (36 exact pinned literary revisions, 363,819 characters,
SHA-256 `41a1ada3caabea2909976372ca6312fb8a478f2d0d87c088f304fcb30c52fdbc`).

It reuses the separate fail-closed revision/body replay validators and the v1
aggregate lexical CLI; source text exists transiently only during execution.
The GitHub workflow emits reviewed **source-free** JSON and offline HTML as
short-lived CI artifacts, with no prose, form lists or hashes of individual rare
forms. Each work exceeds the 300,000-character calibration floor; that alone does
not prove a source-matched FantLab input, a printable-edition collation, or an
author-fingerprint model. The two editions come from distinct transcription
families; the comparison is descriptive and orthography-sensitive. The v1
lexical report intentionally retains `public_release_ready=false` and
`corpus_admission=NOT_VERIFIED`; its wrapper records verified source replay,
rights evidence and the separate, still-required public Reader review.
**Do not publish the CI artifact on Pages before exact-head acceptance.**

## Reviewed public diagnostic projection (Reader candidate)

The separately reviewed #613 full-text CI result is frozen at GitHub Actions run
[45009800452](https://github.com/drevendev/Scriptorium/actions/runs/45009800452),
artifact ZIP SHA-256
`6c8ab5c170024554e0d92ba116acf0cf028d3bb6abba49e2fb8a86d99a7e2117`
and JSON SHA-256
`90b80850c4a3c7f376bdb4c8deb704c8eac495b3c26b89a5a3c767ae0fbc5d36`.
The public-facing `lexical-grin.html` page and
`assets/grin-lexical-diagnostic.json` are a **new, strictly numeric projection**,
not a publication of the original private JSON or HTML. The original local
`public_release_ready=false`, `metadata_verified=false` and
`corpus_admission=NOT_VERIFIED` claims are **not** changed into a corpus
admission, licensed-source grant, FantLab parity or author fingerprint.

The underlying literary originals by Alexander Grin (1930, 1928) are identified as
public domain on the exact Russian Wikisource works; the first witness is frozen at
oldid 5585836 (az.lib family) and the second at 36 frozen 1965-family chapter
revisions. The new page publishes only aggregate integers/floats, source hashes
and attribution links, no original prose or individual word forms/hashes. Other
edition content, scanner material and unrelated manuscripts are not licensed by
this diagnostic. The page's independent acceptance requires browser desktop,
mobile, keyboard, print and exact Pages-route checks, separate from CI build
or any deployed/live claim. M2 stays **0/5**.

## Reproduce the reviewed public CSV offline

From an installed checkout, regenerate the 59-row (including header) public
Grin CSV from the exact reviewed public JSON, without fetching either book:

```console
python -m scriptorium.grin_lexical_csv assets/grin-lexical-diagnostic.json --output replay.csv
python -m scriptorium.grin_lexical_csv assets/grin-lexical-diagnostic.json --check assets/grin-lexical-diagnostic.csv
```

Without either option, the command writes the same CSV to stdout. The
`--check` mode performs byte comparison and never writes; `--output` is
create-only. The input is pinned by SHA-256
`d4b158f4249d10a961e0122df05ddeb368f5774e7fa92ce73121e0647255bcb6`
(the reviewed JSON Git blob is `9d4cf11667bc5dba076ccb29d99a7c3650f1cd56`).
Even whitespace changes or newly inserted metadata are refused before
parsing. This is intentionally not a general private-report converter:
use `scriptorium distinctives --report` for that separate local format.
The source-free public JSON/CSV, original book identities, measurements and
scientific scope are unchanged; corpus admission remains NOT_VERIFIED and
M2 remains 0/5.

## Independent cross-author pair (CI candidate)

The second frozen pair compares Andrei Bely's *The Silver Dove* (Wikisource
oldid 5588003, 1990 transcription, 563,125 characters) with Alexei Tolstoy's
*The Hyperboloid of Engineer Garin* (oldid 5014458, az.lib transcription,
499,066 characters; exact print edition unresolved). Both retained source
manifests identify the original Russian works as public domain. The runner
checks their independent canonical body pins and legal flags before either
network request, replays both source validators, then emits only the existing
source-free lexical aggregates.

```console
python -m scriptorium.bely_tolstoy_lexical_pair \
  --dove-manifest corpus/candidates/source-edition-traces/bely-silver-dove-ru.revisions.json \
  --garin-revision corpus/candidates/source-edition-traces/tolstoy-hyperboloid-garin-wikisource-ru.revision.json \
  --garin-body corpus/candidates/source-edition-traces/tolstoy-hyperboloid-garin-wikisource-ru.body.json \
  --output bely-tolstoy-lexical.json --html-output bely-tolstoy-lexical.html
```

The dedicated CI replay uploads only derived JSON and HTML. A later independent
review must inspect the actual measurements and rights/provenance before a
public numeric projection is prepared. This is a distinct cross-author,
cross-work observation, not an author-identification model or controlled
genre experiment; comparison to the Grin pair is descriptive only. No new
corpus admission, FantLab parity, or public score is asserted.

## Reviewed two-pair Reader and complete CSV

The two-pair numeric projection was independently accepted and published in #646/#647; see the [live acceptance receipt](https://github.com/drevendev/Scriptorium/issues/562#issuecomment-7182930584). The original local artifacts remain private and their release/admission flags remain unchanged. The complete table adds 13 aggregate fields, explicitly labels the two absent Grin token-share fields NOT_RETAINED (not zero), and reports cross-minus-Grin differences only for common normalized metrics: percentage points for Jaccard and overlap; bits for JSD, rounded to four decimal places to respect the cross-author receipt. Counts are not compared as rates. No statistical effect, author classification, new corpus admission or FantLab parity is implied.

Replay the combined source-free CSV from the exact accepted projections (no downloads of books):

```console
python -m scriptorium.lexical_pairs_csv assets/grin-lexical-diagnostic.json assets/bely-tolstoy-lexical-diagnostic.json --check assets/lexical-pairs.csv
```

Use `--output` for a new file or omit it to write stdout. The fixed schema `scriptorium-reviewed-lexical-pairs-csv-v1` includes pair, section, field, value, unit and status. Both receipt digests are checked before parsing. The export is deterministic and carries the original source identities, exact retained precision, review receipts, methodology and scientific boundaries, not prose or per-form data. Actual publication of this added table/export requires separate exact-head browser and live verification.


## Read both reviewed pairs from the installed CLI

```console
scriptorium lexical-pairs --root . --format markdown
scriptorium lexical-pairs --root . --format markdown --output pairs.md
scriptorium lexical-pairs --root . --format html --output pairs.html
scriptorium lexical-pairs --root . --check assets/lexical-pairs.csv
scriptorium lexical-pairs assets/grin-lexical-diagnostic.json assets/bely-tolstoy-lexical-diagnostic.json --format markdown
```

The Russian Markdown report shows all 13 retained aggregate fields with units,
three precision-aware signed deltas, all four edition identities and normalized
hashes, and both reviewed CI/projection identities. The two missing Grin token
shares stay NOT_RETAINED. The command reuses the immutable projection digest
checks and the existing CSV arithmetic; it does not fetch or analyze books.
Use two explicit JSON paths or a checkout via `--root`, not both. CSV remains the
default and its bytes are unchanged. `--check` compares the selected format's
bytes without writing; `--output` creates a new file only. This is diagnostic
replay, not corpus admission, author identification or FantLab parity (M2 0/5).

The standalone HTML version shows the same exact measurements and edition
identities, three native fixed-scale comparisons, a keyboard-focusable numeric
table and print styling. No scripts or external resources are required; the CI
provenance links are optional navigation. It validates the same two immutable
receipt digests and can be replayed with `--format html --check pairs.html`.
This does not change the canonical CSV or the public Pages site.

### Standalone CI preview without a checkout

See [the offline bundle guide](LEXICAL_PAIRS_OFFLINE.md). The Reader workflow
stages only the existing tested wheel and the two public aggregate JSON receipts,
with instructions and SHA-256 digests. A fresh wheel install and real CLI replay
in a separate network namespace must succeed, including byte-exact CSV and
modified-receipt refusal, before retaining the seven-day Actions artifact.
No external package-registry release or new reuse license is implied.


## Equal-token lexical richness (separate private extension)

Both `lexical-richness` and `lexical-windows` also accept local unencrypted EPUB
books directly, including mixed TXT/EPUB pairs:

```console
scriptorium lexical-richness book.epub revision.txt --left-kind epub --right-kind text --sample-size 1000 --format html
scriptorium lexical-windows book.epub other.epub --left-kind epub --right-kind epub --window-size 1000 --random-baseline --dispersion --format html
```

Declare both kinds together (`text` or `epub`); omitting both retains UTF-8 text
input regardless of the filename. The same bounded local extractor as `distinctives`
reads EPUB spine text in memory. Equivalent TXT and extracted EPUB bodies produce the same report bytes, not archive
identity. All four `lexical-windows` formats and JSON/CSV/HTML `lexical-richness`
retain normalized body digests; the historical `lexical-richness` Markdown
projection contains only its displayed aggregate evidence. For archive provenance use `scriptorium epub` separately. No intermediate
text is written; existing scientific and privacy boundaries are unchanged.

Raw distinct-form totals generally increase with text length. To compare the
expected number of observed surface forms at the same token count, use the
installed Reader command (the original `python -m scriptorium.lexical_richness`
entry remains equivalent):

```console
scriptorium lexical-richness left.txt right.txt
scriptorium lexical-richness left.txt right.txt --sample-size 500 --sample-size 5000 --format json --output richness.json
scriptorium lexical-richness left.txt right.txt --sample-size 1000 --format csv --output richness.csv
scriptorium lexical-richness left.txt right.txt --sample-size 1000 --format html --output richness.html
```

The CSV is a deterministic UTF-8 table, one row per requested sample size, with six-decimal numeric values, explicit status, profile and whole-text hash/count evidence on each row. Empty numeric cells mean unavailable, not zero. It contains no manuscript text, word forms or input paths. The same create-only output policy and private descriptive limits apply; the CSV is not a corpus admission or a statistical confidence report.

The standalone HTML uses the same freshly computed aggregate report. Each sample size has two labelled meters on a common zero-to-sample-size scale, exact six-decimal table values and an explicit signed delta. Scales differ between sample sizes; missing observations have no meter and are never zero. The report includes input counts, whole-input hashes, profile identifiers and short-text cautions, with responsive and print styling and no scripts or remote resources. Open the new local file in a browser; no network or publication is required. The HTML has the same private, create-only boundary as JSON and CSV.

To replay a previously saved report, repeat the same ordered inputs, input kinds,
sample sizes and format, replacing `--output` with `--check`:

```console
scriptorium lexical-richness left.txt right.txt --sample-size 1000 --format html --check richness.html
```

All four renderers can be checked byte-for-byte, including their final newline.
Success is silent; changed bytes, missing/nonregular/symlink files and simultaneous
`--output` are refused. No saved file is modified. JSON, CSV and HTML also bind
the normalized source fingerprints represented in their bytes. Markdown is a
historical aggregate-only projection: distinct texts with identical displayed
statistics can pass. Use JSON, CSV or HTML for normalized-input evidence. None
of these checks establishes raw EPUB archive identity, rights or FantLab parity.

Profile: `scriptorium-lexical-rarefaction-v1`, separate from the existing
lexical-contrast report and FantLab metrics. Default sample sizes are 100,
1000 and 10000 word tokens; specify up to ten distinct positive integers
through 100000. Each side is sampled conceptually from its own empirical
token positions uniformly without replacement. For N tokens and a form
occurring f times, its probability of appearing in a sample of m positions
is 1 - C(N-f,m)/C(N,m), with the absence term zero when N-f < m.
Summing those probabilities gives the expected distinct surface forms.
See the hypergeometric expectation in [Estimating total species richness:
Fitting rarefaction by asymptotic approximation](https://doi.org/10.1002/ecs2.4363),
equation 1; this adaptation treats token positions as observations and word
forms as categories. The implementation groups equal frequencies and uses a
stable logarithmic product rather than factorials or random sampling.
Results and signed right-minus-left differences are rounded to six decimal
places; the difference is computed from the displayed per-side values.

For example, four occurrences of one form always yield one distinct form
in a two-token sample; four different forms yield two. A side with fewer
than m tokens has a null/NOT_RUN value; no delta is computed unless both
sides have sufficient tokens. No extrapolation or automatic substitution of
a shorter sample. This is not a contiguous-window diversity measure and
ignores token order. It controls sample size, not topic, edition, language,
orthography, coverage or author differences. Compare compatible language and
edition scopes; the command does not authenticate these. No confidence
intervals or author/quality scores.

The existing NFC/casefold surface-form identity is reused (no dictionary,
lemmatization or ё/е folding). The JSON contains only counts, normalized
whole-input digests, profile IDs and aggregate expectations; no frequency
spectrum, individual forms, paths or word hashes. Output is create-only,
local and not publication-ready. The 300000-character floor and all rights,
corpus, attribution and FantLab gates remain unchanged.

### Frozen Grin equal-token diagnostic replay

The existing read-only Grin lexical workflow also accepts an optional
`--richness-output` path on `python -m scriptorium.grin_lexical_pair`.
It computes the equal-token report from the same transient, verified Road to
Nowhere and Running on Waves bodies, after the unchanged source/rights gates.
The original lexical contrast JSON and HTML are unaffected; the distinct JSON
sidecar binds edition IDs, raw and normalized hashes, profiles and counts.
CI checks the previously reviewed 65,072 / 55,778 word tokens and 16,944 /
14,406 distinct forms, and verifies all three default sample rows.
No source words, per-form hashes or frequency spectra are retained. The
sidecar is an extension diagnostic requiring separate review; it does not
establish author identity, corpus admission, a translator effect or FantLab
parity, and is not published to Pages automatically.

### Frozen Bely/Tolstoy equal-token diagnostic replay

The existing read-only cross-author workflow accepts the optional
`--richness-output` path on `python -m scriptorium.bely_tolstoy_lexical_pair`.
It reuses the already pinned Silver Dove (revision 5588003) and Hyperboloid
of Engineer Garin (revision 5014458) original Russian bodies, with unchanged
source replay, legal and size checks. The original contrast JSON and HTML
remain unchanged. The separate JSON sidecar binds both edition IDs, raw and
normalized body hashes, profiles and token/type counts. CI checks the previously
reviewed 88,236 / 71,921 word tokens and 22,707 / 20,858 distinct forms, and
the default 100 / 1000 / 10000 token rows. These totals alone cannot determine
the expectations; the calculation requires the transient exact form counts.

This is a descriptive comparison of two specific editions, not a measure of
author identity, quality, genre effects or FantLab parity. Neither a source
prose excerpt nor individual forms, per-form hashes or frequency spectra
are retained. The sidecar requires separate numerical review before any
public Reader projection; existing public reports are not modified.


### Frozen Grin contiguous-window diagnostic replay

Add `--windows-output grin-windows.json` to the existing pinned Grin replay
command. It independently uses the same `scriptorium-contiguous-lexical-windows-v1`
profile as the Bely/Tolstoy pair: all complete 1,000-token windows with step one,
all normalized surface forms, no dictionary dependency. Expected window counts
from the already verified token totals are 64,073 and 54,779; the distinct-form
sums, minima, maxima and means must be measured from the exact transient texts.
The original contrast and optional equal-token richness outputs are unchanged.
The sidecar binds the same edition IDs, raw/normalized hashes and profiles,
retains only aggregate counts, and requires separate numerical review before
any public projection. Overlapping windows are dependent descriptive
observations, not confidence estimates, author attribution or FantLab UASZ.
No new corpus admission or M2 progress is asserted.


### Compare contiguous windows in your own texts (installed Reader)

Optional `--dispersion` adds the integer sum of squared complete-window distinct-form counts and population standard deviation (forms per window), with profile `scriptorium-window-population-dispersion-v1`. For count n, integer sum S and sum of squares Q, SD = sqrt(nQ − S²) / n, rounded to six decimal places (half-even). The same rolling pass accumulates these moments without retaining a series. No windows: Q=0 and SD=null; one window: SD=0. This measures within-text variation, not sampling uncertainty, a confidence interval or a significance test. It composes with `--random-baseline`; default reports remain unchanged.

Optional `--random-baseline` compares the mean of all complete contiguous
windows with the expectation for uniform token positions sampled without
replacement at the **same window size**, using the same normalized surface
forms. This reuses `scriptorium-lexical-rarefaction-v1`; the additive
`scriptorium-window-random-baseline-v1` sidecar is included only when requested.
Both means/expectations use their reported six-decimal values. The signed
difference is contiguous mean minus expectation (forms); the relative
difference is 100 × difference / expectation (percent, six decimal places,
half-even rounding). Missing complete windows yield null baseline values,
never zero. A zero is a measured equality, and positive differences are
possible. The sidecar is descriptive, not a statistical test, author profile,
quality score or FantLab UASZ. It needs one whole-input frequency counter
(O(distinct forms)) in addition to the existing token collection; no form
frequencies or individual window observations leave the process.

```console
scriptorium lexical-windows left.txt right.txt --window-size 1000 --random-baseline --format html --output baseline.html
```

With the same bag of tokens, AAABBB versus ABABAB at window size two has
expectation 1.6 in both inputs, contiguous means 1.2 and 2.0, and deviations
−25% and +25%. No inference about author identity follows.

```bash
scriptorium lexical-windows left.txt right.txt
scriptorium lexical-windows left.txt right.txt --window-size 1000 --format json --output windows.json
scriptorium lexical-windows left.txt right.txt --window-size 1000 --format html --output windows.html
scriptorium lexical-windows left.txt right.txt --window-size 1000 --random-baseline --dispersion --format csv --output windows.csv
```

This private command uses the same `scriptorium-contiguous-lexical-windows-v1`
algorithm as the reviewed frozen-work comparison, without needing a checkout,
network or dictionary. The default window is 1,000 word tokens; choose an
integer from 1 to 100,000. Every complete step-one window contributes one
distinct-form count. The report keeps only the count, sum, minimum, maximum
and mean of these observations plus normalized source digests and profile
identities; individual counts and words are not exported. The signed difference
is right minus left in forms per window.

If a text is shorter than the window, its status is `INSUFFICIENT_TOKENS` and
its mean/minimum/maximum are missing, not zero; a comparison delta is missing
if either mean is absent. For example, with a window of two, the synthetic
sequences `A A A B B B` and `A B A B A B` have means 1.2 and 2.0 respectively.
Order matters, unlike uniform token-position sampling. Overlapping windows
are dependent; these are not confidence intervals, author identification,
or FantLab dictionary-filtered UASZ. Short inputs are explicitly marked
as below the 300,000-character corpus floor. Even longer private inputs
remain unverified for admission and publication.

Both inputs must be local regular UTF-8 text or explicitly declared unencrypted EPUB
files (no symlinks), within the existing 32 MiB input/body limits and EPUB extraction bounds. The optional output path is create-only;
otherwise the report goes to standard output. CSV uses a fixed UTF-8 header and two rows (left/right), with pair metadata repeated; optional dispersion and random-baseline columns stay empty when not requested, and random_baseline_status is NOT_REQUESTED. Missing observations are empty, measured zero is numeric, and profiles, hashes and privacy boundaries accompany the values. Import hash and exact integer moment columns as text to avoid spreadsheet rounding. JSON, Markdown, CSV and standalone HTML include
aggregates and normalized hashes, not manuscript prose. Open the HTML locally
in a browser: it shows both means on a shared zero-to-window-size scale, all
nine observations, the signed difference and input/profile evidence. Missing
means have no meter; no JavaScript or external resources are required. No rights or edition
metadata is authenticated by this command.

### Frozen four-work population dispersion replay

Both pinned pair replay commands accept `--window-dispersion` together with
`--windows-output PATH`. The latter sidecar then includes the versioned
population dispersion profile and exact squared-count sums. Without this flag,
the prior sidecar is unchanged. The existing read-only workflows request the
extension and compare the prior counts, extrema, mean and source identity to
both reviewed public window receipts before accepting the new moments. The
separate Decimal variance calculation checks rounding and moment bounds.
No per-window observations, word forms, source prose, new corpus admission or
FantLab parity; public Reader projection requires separate review.

### Canonical redirected lexical reports

For `distinctives`, `lexical-windows` and `lexical-richness`, ordinary stdout emits the same UTF-8 bytes as `--output` in JSON, Markdown, HTML and CSV, independent of Python's stdout encoding and newline translation. For example, in a shell that preserves native stdout bytes:

```sh
scriptorium lexical-windows left.txt right.txt --format csv > windows.csv
scriptorium lexical-windows left.txt right.txt --format csv --check windows.csv
```

Some shells or editors transcode redirected streams; use create-only `--output` if byte preservation is uncertain. Existing report formats and their scientific boundaries are unchanged.

### Frozen cross-author frequency bands

The existing read-only Bely/Tolstoy replay accepts `--frequency-output PATH` to
produce a separate source-free JSON using the installed frequency-band profile.
It binds the two pinned original Russian editions to the existing contrast report's
normalized hashes, profiles and exact token/type counts. The hosted replay checks
five disjoint bands, their feasible count ranges and both denominators against
reviewed witness totals. Existing default contrast and other sidecars stay unchanged.
Absolute frequency bands are sensitive to length; this is descriptive, not author
attribution, corpus admission or FantLab parity. Public Reader projection requires
later numerical review of the real replay. No individual forms are retained.

### Spreadsheet export of private frequency bands

```sh
scriptorium lexical-frequency left.txt right.txt --format csv --output frequency.csv
scriptorium lexical-frequency left.txt right.txt --format csv --check frequency.csv
```

Ten rows (five fixed bands per side) include integer type/token counts, separate
six-decimal percentage shares, both denominator totals, input length and normalized
digest, profile identities and scientific limits. UTF-8, LF, final newline; empty
input shares are blank with status `NOT_RUN_EMPTY`, unlike observed zero shares.
Import digests as text. Output is create-only; exact replay refuses changed bytes
without rewriting them. No source forms, manuscript text, edition verification,
corpus admission or FantLab parity. Existing Markdown and JSON bytes are unchanged.

### Offline visual report of private frequency bands

```sh
scriptorium lexical-frequency left.txt right.txt --format html --output frequency.html
scriptorium lexical-frequency left.txt right.txt --format html --check frequency.html
```

Open the standalone file locally. Two separate 0–100% meter tables show exact
counts and six-decimal shares by occurrence band, with visible missing values and
whole-input evidence. No JavaScript, network requests, source forms or paths.
Short-text, rights and FantLab limitations remain unchanged. JSON, Markdown and CSV
bytes are unchanged.
