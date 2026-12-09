# Stream aggregate-only lexical analysis

- Share the existing v1 token matcher through a lazy internal iterator. Preserve public tuple APIs and normalized span offsets.
- Dictionary-free vocabulary, private equal-token richness and lexical contrast consume forms without materializing token/form sequences. Dictionary-window and contiguous-window behavior is unchanged.
- Local Python 3.13.5 exact-base wheel comparison: 165 synthetic inputs across seven result surfaces, byte-identical JSON; three new regression tests passed.
- A repeated 4,000,000-byte synthetic input measured with tracemalloc: vocabulary peak 126,667,065 -> 15,360,258 bytes; richness 126,678,387 -> 15,371,300; contrast 131,468,611 -> 15,361,466. These are traced allocations for this fixture, not a general RSS or full-analyzer guarantee.
- Full hosted CI/later acceptance pending. No metric/profile, public data, corpus or parity change.
