# Stream scalar sentence aggregates

- Keep the public text-v1 tuple sentence API and exact boundaries/offsets; share an internal lazy iterator with the general, narration and dialogue sentence count/length calculations. No metric/profile changes.
- Local Python 3.13.5: four retained wheel module blobs matched exact base 4008d7aff016ce20193631588f894d97254b213b. Three regression tests passed (explicit normalized offsets and empty/invalid input, 243 scalar cases and allocation bound). Separate baseline replay: 547 span sequences and 1,094 complete JSON reports (including dictionary-dependent complete windows) had identical SHA-256 sequences; combined digest 6e41a36e3c4045a7c51fc41e2e976577be23c0e672691423750db43fb75e86ec.
- Synthetic 50,000 short repeated sentences: full analysis traced peak 20,037,615 -> 1,004,717 bytes. Python allocation peak only, not RSS, universal bound or speed claim. Paragraph spans, vocabulary and other structures can still grow.
- #767 confirmed merged. Exact-head full CI and distinct later acceptance pending; no public dataset, corpus or parity change.
