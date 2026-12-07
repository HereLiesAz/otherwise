# Todo

- [x] Data tree, NOTICE, LICENSES, docs/DATASETS.md
- [x] Kotlin module renamed, image mode removed (47 JVM tests, JS and Wasm compile)
- [x] npm package (selection and feedback layer, CLI, compiled engine), 9 tests plus CLI regression
- [x] Python port, 67 tests
- [x] Skill builder, data package builder
- [x] .azp package built and verified (docs/AZP.md); store submission awaits Az
- [x] SWOW and idioms in every distribution (hard deps; scripts/verify-fresh-install.sh; BundledDataTest)
- [x] IMAGE_PREMISE mode in Kotlin, JS CLI and Python (meanings only; goldens in tests/fixtures/prompt-image-premise-golden.txt)
- [ ] Version bump (minor, additive) before tagging, after Az confirms the tag plan
- [ ] CI: central workflows requested in .github/workflow-request.yml; first central run unverified
- [ ] Publish (needs Az's go-ahead and accounts, docs/PUBLISHING.md)
- [ ] Python parity for the JS CLI's select/swow subcommands (not ported)
- [ ] Confirm VerbNet license; Infinite Prompts consuming otherwise (separate plan)

- [ ] Validate the intent-discovery hypothesis with controlled human comparisons; calibrate or replace the provisional experiment-selection model, and design schema evolution and cross-task preference transfer (docs/INTENT-DISCOVERY.md).

## Research corpus follow-through (2026-12-07)

- [x] Materialize graphs and sparse vectors for business, creative, music, materials, crossbee and scienceverse titles (research/corpora/derived)
- [x] Stream the 110 pinned STM full-text articles into derived/stm (stm_fulltext.py) and delete research/corpora/stm-fulltext
- [x] Wayback ingestion (wayback_collect.py, offline tests)
- [x] Secondary graph retrieval in the Python engine (otherwise.secondary, `secondary` command, `rank --secondary --secondary-json`)
- [ ] Merge HereLiesAz/workflows#266, then dispatch research-corpus-acquisition for a first live Wayback run (archive.org is unreachable from the build container)
- [ ] Secondary retrieval in the JS and Kotlin engines (Python only for now)
- [ ] raw STM text remains in git history before this change; rewriting history is Az's call
