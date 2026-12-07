# Samgin counted-dash position inventory

- Add an optional replay sidecar for the exact four-part frozen composite under punctuation-v2. Count each included dash glyph in exactly one positional bucket: paragraph-leading, between alphanumeric characters, whitespace-adjacent, or other (in that precedence); separately count excluded token-internal ASCII hyphens.
- Refuse body/profile/count drift against 558,916 words and 34,516 counted dash events. Preserve the existing metric and scope artifacts; no new prose, lexical forms or source acquisition beyond the existing replay.
- This is descriptive diagnostic evidence, not grammatical attribution, a FantLab rule, a new corpus admission or parity. Independent hosted replay and later acceptance required. Local independent synthetic control: one mixed-glyph fixture plus 4,096 paragraph-start controls; full repository tests NOT_RUN locally.
