# Balanced pairings: six-book current-profile diagnostic

Run from the installed Reader or repository:

    python -m scriptorium.voice_pairing_diagnostic

The output is source-free JSON, using the exact reviewed historical snapshot
and current Anna receipt. It recomputes all 15 unordered partitions of the
same six books into three pairs. For each of 90 folds, the held-out book
is excluded from all training centroids, exactly as in the current holdout.
Word weights, eight features and tie rule are unchanged.

The actual author pairing matches 2 of 6 folds. Across all pairings the counts
for 0 through 6 matching folds are 4, 2, 3, 3, 3, 0, 0. Six pairings score
strictly higher, two other pairings tie the actual score. This is not a
significance test: exchangeability of these deliberately selected books is
not established. The pairs are hypothetical groups, not authors or labels
to add to the corpus. No tuning, classifier accuracy, public site, M2 or M3
promotion follows.
