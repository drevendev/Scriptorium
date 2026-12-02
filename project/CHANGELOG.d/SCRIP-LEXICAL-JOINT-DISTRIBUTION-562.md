# SCRIP-LEXICAL-JOINT-DISTRIBUTION-562 — 2026-12-02

Refs #562; follows #644. Reject jointly impossible saved empirical token-overlap
percentages and Jensen-Shannon divergence in bits across JSON/CSV/Markdown/HTML
replay. Let d = total variation = 1 - overlap/100. For the equally weighted
mixture M=(P+Q)/2, Pinsker in natural-log units gives each KL(P||M) and KL(Q||M)
at least d²/2; converting to bits gives JSD >= d²/(2 ln 2).
For each pooled type, put t=p/(p+q); binary entropy h(t) is concave and lies
above the straight lines from (0,0) to (1/2,1) to (1,0). Thus
1-h(t) <= |2t-1|. Summing with weights (p+q)/2 gives JSD <= d.
Allow independent six-decimal rounding in each reported unit, plus numerical
guard 1e-12. These are necessary, not sufficient, conditions; no source or rights
authentication. Legacy artifacts lacking token overlap retain existing checks.
Builder and valid report bytes unchanged. No corpus, public Pages or parity change.

Independent arithmetic experiment: all 15,376 ordered pairs of nonempty
three-type vectors with counts 0–4 pass the bounds after rounding; exact
upper-bound rounding control (33.333333%, 0.666667 bits) passes; forged
(100%, 0.5 bits) and (20%, 0 bits) fail. Repository integration CI and later
exact-head acceptance pending. #698 has zero exact-head check runs at selection;
this independent slice does not overlap its files or acceptance.
