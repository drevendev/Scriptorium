# Deterministic vocabulary profile

Vocabulary profile: `scriptorium-vocabulary-v1`  
Metric profile: `scriptorium-metrics-v3`  
Metric contract: `fantlab-2022-v1`

Status: **inferred compatibility candidate**.

FantLab's public methodology defines the high-level vocabulary family: unique words,
active dictionary vocabulary, active non-dictionary vocabulary, and UASZ windows of
3,000, 10,000 and 100,000 words. It also says UASZ counts unique dictionary words after
removing repeats and excluding non-dictionary words. The production dictionary,
lexical-normalization details, exact scalar window placement/step and aggregation policy
are not public. Scriptorium therefore keeps each candidate choice versioned and visible.

Primary methodology evidence: `https://fantlab.ru/article374`.

## Lexical identity

`scriptorium-vocabulary-v1` takes the ordered `scriptorium-text-v1` word tokens and uses
Unicode NFC followed by Unicode `casefold()` as lexical identity. The same NFC +
case-fold rule is applied to explicit dictionary entries before membership checks and
dependency hashing. It deliberately does **not**:

- lemmatize words;
- fold `ё` into `е`;
- alter the text profile's internal hyphen/apostrophe behavior;
- guess spelling corrections or morphology.

Consequently `Кот`, `кот`, and `КОТ` are one candidate lexeme, and canonically equivalent
spellings such as composed `ёж` and decomposed `е` + U+0308 + `ж` share one candidate
identity. Different inflected forms remain different lexemes. This is an inspectable
reconstruction, not a claim about FantLab's private lexical pipeline.

`fantlab.vocabulary.unique_words` is available without any external dictionary and is
the number of unique candidate lexemes in the input.

## Dictionary dependency

Scriptorium does not bundle or silently select a dictionary for this profile. The caller
may supply an explicit lexeme collection only together with a non-empty dictionary
profile ID (a nonempty UTF-8-encodable string after trimming surrounding whitespace).
Non-text and malformed Unicode profile IDs are rejected before reading the dictionary.
The collection is normalized with the same NFC + case-fold rule,
deduplicated, and bound into the metric artifact as:

```text
dependencies.vocabulary_dictionary.profile
dependencies.vocabulary_dictionary.normalized_lexemes_sha256
dependencies.vocabulary_dictionary.lexeme_count
```

The SHA-256 covers the canonical sorted normalized lexeme set, so canonically equivalent
Unicode spellings yield the same dependency identity while genuinely different
collections cannot be hidden behind the same profile label without changing the artifact.

Without this dependency the following values are `null`, never fabricated as zero:

- `fantlab.vocabulary.active_dictionary`;
- `fantlab.vocabulary.active_nondictionary`;
- `fantlab.vocabulary.uasz_3000`;
- `fantlab.vocabulary.uasz_10000`;
- `fantlab.vocabulary.uasz_100000`.

Even when a dictionary is supplied, Scriptorium does **not** claim it is FantLab's
production dictionary. Benchmark rows depending on it therefore remain `unresolved`
until dictionary identity/version compatibility is independently established.

## Active vocabulary candidate

With an explicit dictionary dependency:

- active dictionary vocabulary = unique candidate lexemes present in that dictionary;
- active non-dictionary vocabulary = unique candidate lexemes absent from it.

Both are `public_definition` / `inferred`: FantLab publishes the semantic family, while
its exact dictionary/version and lexical normalization remain open compatibility work.

## UASZ scalar candidate

For each N in 3,000 / 10,000 / 100,000, the v1 scalar candidate is:

1. take every **complete contiguous N-token window**;
2. advance the window by one token each time;
3. exclude lexemes absent from the explicit dictionary;
4. count unique remaining dictionary lexemes in that window;
5. return the arithmetic mean across all complete windows.

The scalar UASZ implementation streams each complete-window count into an exact
integer sum, then performs one final division. This keeps the original v1
values and profile ID unchanged while avoiding a potentially huge tuple of
counts for book-length manuscripts. Its counter needs space proportional to
the current window (at most N distinct lexemes), not the total window count;
the optional `rolling_unique_dictionary_counts` series API still materializes
a tuple by design.

A text shorter than N has no complete window and returns `null`. Incomplete tail windows
do not contribute. The implementation maintains a rolling frequency counter, so each
window family is O(number of words) rather than rebuilding a set for every position.

FantLab's exact window step, edge policy, dictionary and scalar aggregation are not
published. These choices remain `inferred` until source-matched benchmark pressure can
discriminate them. The scalar artifact remains unchanged. The separate opt-in library API below exposes an inferred series for graphing.

## UASZ-3000 dynamics (opt-in)

```python
from scriptorium import analyze_uasz_dynamics

report = analyze_uasz_dynamics(
    "кот пёс " * 1501,
    dictionary_words=["кот", "пёс"],
    dictionary_profile="example-v1",
)
assert report["counts"] == [2, 2, 2]
```

The `scriptorium-uasz-3000-dynamics-v1` report records the vocabulary profile,
dictionary identity/digest, total token count, complete window count and integer
counts of unique dictionary forms. Each count starts one token after the previous
one; the first start is zero-based. Out-of-dictionary tokens still occupy positions.
A short input produces an empty series and null mean/start, while an explicit empty
dictionary yields zero counts for existing complete windows. The mean is identical
to the scalar candidate. The explicit series retains one integer per window and
uses a window-bounded rolling counter. No source forms or text are returned. This
is a local API, not a public Pages feature; do not publish private manuscript series.
FantLab's plotting step and dictionary remain unknown.

## Contiguous surface-form extension

The separate `scriptorium-contiguous-lexical-windows-v1` profile (CLI:
`scriptorium lexical-windows LEFT RIGHT --window-size 1000`) counts all
normalized surface forms, without dictionary filtering. Its count, integer sum,
minimum and maximum are accumulated in one pass over the existing rolling
iterator; the mean retains the same final division and six-decimal rounding.
No per-window series or whole-work membership set is retained by the
window summary. Its shared rolling counter uses window-bounded space in
unfiltered mode, without changing the explicit dictionary requirement of
the inferred UASZ path (an empty dictionary still counts zero). The report
still materializes normalized tokens and a separate set to count distinct
forms across the entire input; this is not a streaming file reader or an
end-to-end constant-memory guarantee. Missing complete windows still produce null extrema
and mean, with zero count and sum. No metric/profile or receipt schema changes.

## Benchmark boundary

The benchmark harness exposes all six vocabulary fields when the captured reference has
them. `unique_words` can participate in the ordinary source-provenance gate without a
dictionary. Dictionary-dependent integer counts are `not_run` when no dictionary value
was produced; if an explicit dictionary is supplied, their numeric comparison remains
`unresolved` because FantLab dictionary compatibility is not established.

UASZ values use the frozen benchmark v1 `unresolved_precision` rule. Therefore a missing
UASZ actual value is still an `unresolved` row rather than `not_run`: the comparison
schema deliberately freezes all `unresolved_precision` rows to `result: unresolved`.
Visible decimal digits are not used as a precision oracle.

## Verification boundary

Golden tests cover lexical normalization including composed/decomposed Unicode equality,
missing-dependency behavior, active-vocabulary partitioning, immutable dictionary
identity, rolling-window edge behavior, the real 3,000-token window size, artifact/schema
identity, and benchmark admission behavior.

None of these tests promote the profile from `inferred` to `reproduced`. Source-matched
FantLab benchmarks and a justified dictionary compatibility story remain required.
