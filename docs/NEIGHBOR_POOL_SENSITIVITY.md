# Catalogue sensitivity of metric neighbors

The optional `metric-neighbors --pool-sensitivity` audit ranks every compatible measured peer, then removes one non-anchor edition at a time and recomputes the three normalization ranges. It reports the first surviving peer under the original (fixed) ranges and under the recalculated ranges, plus the maximum position change among the surviving peers. It is not a confidence interval, an authorship classifier, or evidence of FantLab parity. The original default and `--sensitivity` (leave-one-metric-out) modes are unchanged; the two audits are mutually exclusive.

```sh
scriptorium metric-neighbors silver --expanded-beketova --current-anna-receipt anna-current.json --pool-sensitivity --format html --output pool.html
scriptorium metric-neighbors silver --expanded-beketova --current-anna-receipt anna-current.json --pool-sensitivity --format html --check pool.html
```

Use the exact reviewed Anna receipt as for the existing current-profile ranking. The flag implies `--all-peers`. JSON and CSV include every survivor's distance for every fold; Markdown and HTML show the baseline ranking and the summary of each fold. The opt-in CSV schema differs from ordinary neighbor CSV. The baseline uses the complete compatible pool. If a fold has no remaining peer or no variation, the ranking and rank shift are unavailable, not zero. The numerator and denominator for first-neighbor changes count ranked folds where the original winner survives; unranked surviving-winner folds are reported separately. Equal exact distances retain catalogue order. No source prose is included.

The CSV baseline row also records the exact anchor identity and metric strings, ordered compatible pool, exclusions, original ranges, distance unit, baseline method and evidence URLs. Together with the complete peer observations and omitted keys this is enough to reconstruct every ranked fold from the CSV alone. Import cells as text; the evidence is descriptive, not a new measurement or confidence interval.
