# Stream scalar token aggregates

- Use the existing lazy text-v1 token iterator for general word count/mean length and lexical ASCII hyphen offsets. Keep the public tuple tokenizer and all 29 metric values, definitions, profiles, dictionary behavior and normalized hashes unchanged.
- Local Python 3.13.5, exact base 9068c3197a777893d0dc62e4039a2f6b190140bb: four relevant module blobs matched the retained Reader wheel. Two new regression tests passed (243 scalar/offset cases and sparse-hyphen memory bound). 486 complete JSON artifacts with and without dictionary matched the old implementation byte-for-byte; combined SHA-256 ec878f0cfe174061a1a59e3d18c5a5937f5093f0d870d604d0938eb1da154ce6.
- Synthetic 100,000 repeated words plus a short punctuation suffix: full analysis traced peak 38,931,647 -> 3,603,171 bytes; sparse-hyphen offset scan 18,929,115 -> 2,775 bytes. These are Python allocation peaks for this fixture, not RSS or a universal bound. Dictionary vocabulary, sentence spans and hyphen-offset sets can still grow with input.
- #766 confirmed merged; no UI or science gate change. Full exact-head CI and separate later acceptance pending.
