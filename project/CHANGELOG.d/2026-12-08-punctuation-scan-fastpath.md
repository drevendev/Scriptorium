# Punctuation-v2 scanner fast path

Replace the per-character compound scan with ordered regex alternation over existing
event spellings, keeping lexical ASCII hyphen offsets and all event precedence intact.
No change to the metric profile, corpus, or FantLab claims. A differential test
retains the old scanner as an oracle, covers exhaustive short strings and seeded
Unicode/layout cases, and checks long synthetic inputs. Full exact-head CI required.
