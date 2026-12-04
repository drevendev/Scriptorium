# SCRIP-LEXICAL-OVERLAP-SUPPORT-562 — 2026-12-02

Refs #562; follows merged #699. A saved comparison with one shared type and
one exclusive type per side, three tokens per side, cannot have 10% or 70%
empirical overlap even if its reported divergence satisfies the TV/JSD bounds.
For shared support S and token counts L,R, each shared type contributes at least
1/max(L,R). Exclusive types consume at least one token apiece, giving the upper
bound min((L-left_only)/L, (R-right_only)/R). Apply both bounds in percentage
units with independent six-decimal rounding. The disjoint case remains zero.
These are necessary constraints on declared aggregate evidence, not source
authentication or exact joint feasibility. Shared support is inferred from
witness counts and the existing eligibility partition, so token-only reports
are also covered. Historical reports without token overlap remain readable.

Independent arithmetic enumeration: 46,225 ordered nonempty pairs of
three-type count vectors (0–5 per type), zero false refusals; both impossible
controls rejected. Added all-format replay regression candidates, including
rounded limits, unequal token totals, disjoint/identical/empty and optional
type fields. Integrated tests pending. No new corpus, public Pages content,
metric definitions or FantLab parity. #698 remains held: no native exact-head
checks/runs; no applicable dispatch or rerun connector action.
