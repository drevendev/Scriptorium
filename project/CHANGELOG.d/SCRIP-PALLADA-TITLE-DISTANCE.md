# Pallada bounded index-title distance diagnostic

- #736 merged at 39266438. Verified replay had 0/4 anchor matches; no print/body qualification.
- #723: compare only the existing normalized index-title digest on the same 13 pinned pages, with Levenshtein distances 0–2 and 1–5 contiguous whitespace tokens. Report counts for all qualifying windows, at most the first 32 offsets per page, truncation and same-nonspace equality. No text output, automatic corrections or boundary selection. Baseline receipt stays unchanged; separate optional sidecar.
- Five synthetic tests passed locally in an isolated copy of the new functions and existing normalization. Full checkout unavailable (DNS); DjVuLibre unavailable. Commons public thumbnails for physical 534/535/573 unavailable; index title is not scan transcription. Actual exact-carrier sidecar pending hosted CI. M2 and corpus unchanged.
