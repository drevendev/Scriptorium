# Current catalogue standalone input (#794)

Base `60d4fd9b77d2b5b532c0d100233e7099a17f1a6b`; #843 merged, both push workflows succeeded. Add `--catalog` to accept either exact historical CSV by digest without a repository layout. Reject `--root`/`--expanded` conflicts, keep create-only export and byte-exact check. Preserve all prior data/profile contracts. Isolated CLI path checks: 18 assertions with mock generator; full exact-input tests and later acceptance pending. Local checkout DNS unavailable.
