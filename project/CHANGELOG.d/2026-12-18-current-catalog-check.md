# Current catalogue CSV replay check (#794)

Base `bfe6eb7c4c07c0a5cd8e5eea54821715133c0ed0`; #842 merged and both push workflows succeeded. Add read-only `--check` to the existing current catalogue CSV v3 CLI. Regenerate from the same pinned inputs, compare exactly (including BOM and CRLF) using a bounded candidate read, and refuse changed bytes, wrong variant or conflicting modes. Preserve all output bytes, historical catalogues and scientific gates. Local Git DNS failure; full exact-input tests pending hosted CI and later independent acceptance.
