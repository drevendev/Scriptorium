# Reject impossible compound punctuation character budgets

- Extend the existing private comparison validation from a disjoint event lower bound to the minimum glyph widths of four compound categories under the current text-v1/metrics-v4/punctuation-v2 profile. Ellipsis may occupy one Unicode character. Unknown profiles retain the previous validation; no metric, artifact schema, or benchmark change.
- Independent Python 3.13.5 necessary-bound oracle using the pinned scanner/token patterns: 111,111 synthetic strings, 14/14 category minimum widths and five impossible controls checked. This is an isolated arithmetic/scanner oracle, not the actual repository test suite. Local checkout DNS unavailable; added real-engine comparison regressions, exact-head CI and later acceptance required.
- #805 confirmed merged at db9468b9236a2be7519cb752479fdc619306af15; both integration workflows succeeded. No new corpus, public data, rights, or M2 credit.
