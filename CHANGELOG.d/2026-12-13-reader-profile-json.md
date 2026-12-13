# Reader profile-corrected JSON candidate

- #794: derive snapshot v3 from either exact historical/expanded snapshot, editing only Anna's historical metrics/punctuation profile and adding provenance. Pair JSON v2 is opt-in and declares profiles separately per side; mixed-profile differences are omitted conservatively. All observations, missingness and v1 consumers remain unchanged.
- Tests cover reversible bytes, both source identities, all 220 ordered comparisons, and CLI refusal of unsupported output formats. Hosted verification and later independent acceptance pending. No new corpus, public Pages changes or M2 advancement.
