# Installed offline cohort weighting

- Reuse the existing #685/#686 private source-free report through `scriptorium cohort-weighting`, with default installed snapshot identity/profile validation shared with measured-pair and explicit snapshot mode retained. JSON/HTML bytes and scientific boundaries unchanged on the pinned snapshot.
- Local Python 3.13.5: six base blobs matched the retained wheel; three new tests passed, including digest mismatch refusal, explicit-input no fallback and create-only output. Both outputs matched the previous explicit invocation byte-for-byte (JSON SHA-256 af5629b81255d09be18905bcd4b3f5106f737f21904ee70ae1f97c82ccbbeed8; HTML 8317441a4dbf80177e86f5d23c00817ad1eea208d7750c20e7f60225a5f9610e). Add installed-wheel smoke for both formats.
- #770 confirmed merged. No new corpus, metric or public Pages projection; existing private diagnostic remains descriptive, M2 0/5. Later exact-head acceptance required.
