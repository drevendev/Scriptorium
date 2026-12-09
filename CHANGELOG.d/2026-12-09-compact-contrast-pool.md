# Compact lexical contrast pool

- Follow merged #762, targeting its high-diversity limitation rather than tokenization again. Reuse one sorted unique union list for overlap and Jensen-Shannon; stream contributions and count eligible forms without a separate list. Keep the original arithmetic and sorted contribution order.
- Python 3.13.5, exact-base module and dependency Git hashes matched retained wheel. 1,024 rendered synthetic outputs identical (SHA-256 a6881177c500efe333a4c4bfb2696a56f9c3a71d7a7f75c6d32906664be2f33c). Three new regression methods passed, including 512 seeded oracle comparisons.
- Three synthetic pairs with 45,000 distinct forms per input, each input 764,999 UTF-8 bytes: disjoint, partial and identical pools. All JSON bytes unchanged. Peak traced allocations: 20,993,712/20,993,641/20,993,688 -> 11,721,673 bytes each. Single-process tracemalloc observations, not RSS or general speed claims.
- Full hosted CI and later acceptance pending. No source text, public data, corpus, profile or parity changes.
