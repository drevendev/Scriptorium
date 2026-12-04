# Contiguous lexical windows — candidate

Refs #562; complements merged #705. Compare every complete contiguous 1,000-token
window, stepping one token at a time, using all normalized surface forms rather than
FantLab's unknown dictionary. Report count, integer sum, min, max and mean only;
overlap makes observations dependent. No per-window or per-form output. The
existing exact-source Bely/Tolstoy replay binds the separate optional report to
the same frozen witnesses and preserves existing contrast and rarefaction files.
No new corpus admission, attribution, confidence or parity. Independent exact-head
replay and acceptance required before any public projection. Queue unchanged while
#698 owns overlapping state edits.
