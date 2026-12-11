# Perelman DjVuLibre security replay

- Ubuntu USN-9763-1 (2026-12-10, https://ubuntu.com/security/notices/USN-9763-1) updates Noble DjVuLibre to 3.5.28-2ubuntu0.24.04.3. Jobs 149460852550 and 149460851402 failed with APT exit 100 before extraction because the old binary requires the old library.
- Pin and verify both binary and library to .3 for the two Perelman replay jobs. Preserve immutable .2 receipts and strict historical validation. The separate .3 replay must match every historical receipt field except the explicitly verified package version; retain the actual .3 version in new source-free CI evidence. Any measurement or provenance drift refuses.
- Local Python 3.13.5: two synthetic regression tests passed against exact base modules from the retained Reader wheel. No actual .3 extraction, hosted acceptance, corpus admission, body/print equivalence or FantLab parity claimed yet. Pallada workflows remain a separate scope.
- #773 is already merged at 74894302; post-merge Pages and Reader runs 48655329710 / 48655329807 succeeded.
