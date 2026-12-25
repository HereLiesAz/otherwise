# Todo

- [x] Data tree, NOTICE, LICENSES, docs/DATASETS.md
- [x] Kotlin module renamed, image mode removed (47 JVM tests, JS and Wasm compile)
- [x] npm package (selection and feedback layer, CLI, compiled engine), 9 tests plus CLI regression
- [x] Python port, 67 tests
- [x] Skill builder, data package builder
- [x] .azp package built and verified (docs/AZP.md); the store already lists 0.1.1 (HereLiesAz/azphalt submissions); the update pull request awaits Az
- [x] SWOW and idioms in every distribution (hard deps; scripts/verify-fresh-install.sh; BundledDataTest)
- [x] IMAGE_PREMISE mode in Kotlin, JS CLI and Python (meanings only; goldens in tests/fixtures/prompt-image-premise-golden.txt)
- [x] Version bump to 0.6.0 in every file that carries it (Az chose v0.6.0, 2026-12-15); tag `v0.6.0` itself waits for Az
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
- [x] First live Wayback run through the central workflow (science sector: 2 documents; most pages lack lang metadata)
- [x] Offline translation of untagged and non-English pages (translate_en.py, Argos via CTranslate2)
- [x] Secondary retrieval in the JS engine
- [ ] Secondary retrieval in the Kotlin engine
- [ ] Move the crawler workflow out of HereLiesAz/workflows (destination TBD)
- [ ] raw STM text remains in git history before this change; rewriting history is Az's call
- [x] Sharded, concurrent, disjoint crawler runs with exact merge (shard.py, `--shard I/N`, merge_shards.py, `SHARDED=true` GitLab jobs)
- [x] Common Crawl WET acquisition on the shard framework (`archive_collect.py --crawl --files --shard`; live-checked 8 files, 2 shards, merged)
- [ ] Add the GitLab access-token repository secret (name in `.github/workflows/gitlab-handoff.yml`) so merges fast-forward GitLab main (Az)
- [ ] First live GitLab runs: `BUILD_GRAPHS=true`, then `SHARDED=true` Wayback over all 59 sources and Common Crawl (blocked on GitLab main receiving #25 to #28)
- [ ] Measure shard output size against the 50 MiB cap on a live run; tune `--per-source`

## Evidence by default (Az, 2026-12-07)

Az: the engine must return pertinent results; `--secondary` should be unnecessary. Output option 1: evidence is a second section after the ranked rows.

- [ ] Python: `DataDir.evidence_dir()` (package `evidence/`, then `research/corpora/derived`); `rank` appends a `#evidence` section (one JSON object per ranked pair) by default; `--no-secondary` opts out; `--secondary DIR` only overrides the directory; `--secondary-json` still writes the file
- [ ] Data packages carry `evidence/` (npm and PyPI) built from `research/corpora/derived`
- [ ] JS `rank.mjs` parity
- [x] Tests, README/docs/NOTICE updated; existing rank goldens run with `--no-secondary` where they compare whole stdout
- [ ] Kotlin secondary retrieval (still open)

## More means of acquisition (Az, 2026-12-07)

Build order: USPTO, Gutenberg, Kickstarter dumps, Hacker News, Reddit, StackExchange DIY, RSS.

- [x] Project Gutenberg adapter (`gutenberg_collect.py`, 6 offline tests, live-checked on mathematics)
- [x] Patents (`patents_collect.py`): HUPD and Google Patents live-checked; USPTO Open Data Portal route mocked only. Needs Az: a free USPTO ODP key as a GitLab CI variable `USPTO_ODP_API_KEY`, then a live check
- [ ] Kickstarter (Web Robots dumps), Hacker News (Algolia), Reddit (Arctic Shift, unverified from runners), StackExchange DIY dumps, RSS feeds

## Keeping crawl output (Az, 2026-12-07)

- [x] `save-graphs.yml` + `ci/save_graphs.py` (3 tests): GitLab merge artifact to a draft PR under `derived/NAME`; job lookup and download checked against pipeline 3165287889
- [ ] Run it for Common Crawl pipeline 3165287889 (artifact expires 2026-12-14) after this merges
- [ ] Rerun the science Wayback pipeline after the diagnostics PR (#39) merges

## Empty Wayback sources (Az, 2026-12-07)
- [x] Science rerun 3165467885: 109 documents; about 20 sources returned no captures (large domains).
- [x] `cdx_probe.py` + tests + README section.
- [ ] After merge: run the probe on GitLab, read the variants, fix the collector's queries for large domains.
- [ ] Save graphs: workflow dispatched for pipeline 3165467885 as `wayback-science-2026-12`.

### CDX probe result (2026-12-07, pipeline 3165783320)
- The collector's own query returned 500 rows for cdc.gov, noaa.gov, usgs.gov, mayoclinic.org, medlineplus.gov, mathworld and hyperphysics, which had come back empty in the science run: the empties are transient (success with no rows under load), alongside 503, 502 and read timeouts. Only cs.libretexts.org is empty in every variant.
- [x] Empty CDX answers are asked again (twice, 30 s apart) before a source is called empty; counted as `cdx_empty_retried`.
- [ ] Rerun the science Wayback pipeline after merge; consider pruning cs.libretexts.org.

### Row-level result (2026-12-08, pipeline 3167769546)
- Concurrency refuted (unsharded rerun: same 16 empty). Retry ineffective for these: the answer is deterministic.
- cdc, nasa, noaa, nih, physicsworld, nature, mayoclinic: 500 rows each, 100% `http` (many `:80`), oldest-first (1996-1999; mayoclinic 2014). `canonical()` rejects all, so 0 survive sampling.
- [x] Default `--from 2018` (https era); https-only rule and its test unchanged. Regression test `DefaultWindowTests`.
- [x] Rerun on GitLab (pipeline 3168304042, `--from 2018`): 140 documents (was 109); empty sources 16 -> 3 (feynmanlectures.caltech.edu, noaa.gov, cs.libretexts.org); no failures.
- [x] Pruned cs.libretexts.org (empty in every probe variant, including `--from 2018`).
- [ ] noaa.gov and feynmanlectures.caltech.edu still empty at `--from 2018`; row-level GitLab runs 3172532831 and 3172539967 failed at once with an empty log and no reason exposed (runner or quota, not the script). Rerun `cdx_rows.py --from 2018 --scope noaa.gov/ --scope feynmanlectures.caltech.edu/` when GitLab runs jobs.
- [ ] Save graphs for 3168304042 when asked.

### Last two empty sources (2026-12-11, crawler repo runs 48724385510, 48724644805, 48734876878)
- feynmanlectures.caltech.edu: 0 CDX rows in every variant that answered, including domain-wide. Pruned.
- noaa.gov: 500 rows at `--from 2018`, all `http` (CDX `original` is the crawl URL, not what the site serves), so 0 survived the https-only rule. Fix: `archived_key` treats http (port 80/none) as its https equivalent; refused: other ports, userinfo, non-http(s). Test `test_http_originals_count_as_their_https_equivalent`.
- [ ] Rerun the science Wayback crawl in the crawler repo and confirm noaa.gov yields documents.
- [ ] GitLab is out of compute minutes; crawls now run in `azcamehere/otherwise-crawler` (Actions > Acquire).

## Release 0.6.0 (Az: "Use v0.6.0", 2026-12-15)

- [x] Versions aligned at 0.6.0 (`version.properties`, `kotlin/build.gradle.kts`, `kotlin/data/build.gradle.kts`, `js/package.json` and its data dependency, `python/pyproject.toml` and its data pin, `python/otherwise/__init__.py`, `azp/manifest.json`, `azp/package.json` and lock, `scripts/build_data_packages.py`); docs/PUBLISHING.md and docs/AZP.md state what was checked
- [ ] Az: confirm npm scope `@hereliesaz` and the central `NPM_AUTH_TOKEN`; register PyPI trusted publishers for `otherwise-engine` and `otherwise-engine-data`; first central run is unverified
- [ ] Az: merge the PRs that should be in the release, then tag `v0.6.0` (publishes data packages and engine through the central workflows; data packages must land before the engine)
- [ ] Az: store update PR to HereLiesAz/azphalt (skill 0.6.0) and, if wanted, the seed pack as a new submission (this session has read access only)
- [ ] `scripts/verify-fresh-install.sh` before tagging (needs network installs)

## Aive consumption (request relayed 2026-12-15; HereLiesAz/aive uses the Kotlin module for bisociation)

Aive builds a `BisociativeGraph` from its own memory (Category tags are the hubs) and asks the engine for a prompt per mode. Goal: like-kind work lives here once. Existing public Kotlin signatures stay; additions only. No publish or tag without Az's go-ahead. Kotlin only for now; the Python and JS ports of the new APIs are open (docs/DEVELOPMENT.md step 3 asks for them; Aive needs only Kotlin, so Az decides).

- [x] 1. Canonical pair record: `PairLine` / `PairRecord` / `NoPair` (format and parse of `anchor × remote via hub` and `none: reason`), `PairRecord.toGap()`, `StructuralGap.toPairRecord()`, `synthesisPrompt(pair, mode, options)` (PairRecordTest)
- [x] 2. Untrusted-text option: `PromptOptions(untrustedText = true)` quotes names as JSON strings and leads with one sentence; default output unchanged byte for byte (PromptOptionsTest)
- [x] 3. One-call candidate selection from any graph: `BisociativeGraph.rankCandidates(CandidateOptions)`, least used first, then novelty, then ids; remoteness optional; communities computed once (CandidatesTest)
- [x] 4. Kotlin secondary retrieval: `SecondaryGraph` / `EvidenceSpace` over text inputs, same results as the Python module on a shared fixture (SecondaryGraphTest)
  - [x] evidence-by-default in the JVM data artifact: the data jar bundles every current run (superseded excluded) via the `bundleEvidence` Gradle task; `BundledEvidence.load()` (jvmMain) returns the `SecondaryGraph`; `BundledEvidenceTest` checks every current run is present and none superseded (2026-12-21, Az: bundle all)
- [x] 5. Mechanism suggestions from note text: `MechanismSuggester` (suggestions only, at least two distinct words, never links), loads `core/lexicon.tsv` or an app's own word lists (MechanismSuggesterTest, MechanismSuggesterBundledTest). Coverage is bounded by the word lists: the bundled lexicon needs two of a mechanism's WordNet terms or VerbNet verbs in one note.
- [x] 6. SWOW optional in Kotlin: it already was (`setAssociativeCost`, `wordVector`); docs/DATASETS.md now states what an app without SWOW gets and the Gradle `exclude` (checked in an empty consumer); EngineNeedsNoBundledDataTest guards that engine code never references the data module
  - [ ] Az: a JVM data split (MIT-only core vs SWOW) would make the exclusion unnecessary; it changes what `com.hereliesaz:otherwise` depends on, so not done
- [x] 7. Seed pack: `azp/seed/` (13 system archetypes as mechanism rows plus definitions, 40 rhetorical devices; MIT, original text), `azp/build-seed.js` builds and verifies `otherwise-seed-0.1.0.azp` (kind `asset`; deterministic). SeedPackTest.
  - [ ] Az: sign, publish and store submission; Aive's expected package shape is unconfirmed (asset kind with TSV files is my choice)
- [x] `js/test/cli.test.mjs`: the `rank` helper passes `--no-secondary`; with `research/corpora/derived` present the CLI appended the evidence section and the column checks failed (pre-existing on main, not from this work)
- [ ] Python and JS ports of items 1 to 5 (decision for Az); version bump and tag (Az)

## Superseded runs out of evidence (2026-12-21)
- [x] Data packages omit runs in `derived-superseded.txt`; Python and JS `SecondaryGraph` skip them beside `derived/` (override with an empty list); regression tests in `python/tests/test_secondary.py`, `test_data_packages.py`, `js/test/secondary.test.mjs`
- [ ] Az: new release with the 2026-12-21 snapshot assets, then re-run the Python publish (data package first) now that trusted publishers are registered

## Release v0.7.4 (Az, 2026-12-25)
- [x] Versions aligned at 0.7.4 (`version.properties`, Kotlin, JS, Python, azp, `build_data_packages.py`); the 2026-12-21 snapshot pin points at release `v0.7.4`
- [ ] Az: republish the snapshot release as `v0.7.4` (publishes npm, PyPI, Kotlin; Python data package before the engine)

## Audit fixes: data and release (2026-12-25)
- [x] Release gate (`scripts/release_gate.py`): tag must match every version; tests run before npm and PyPI publishes; Maven publish refuses a mismatched tag
- [x] Translation: zip-slip, redirect and index pinning, hash-checked dependencies
- [x] Saved graphs: contents checked, not only names; package size guard; process-group timeout test now runs its script
- [x] Idiom encoding repaired; HTML markup kept out of title terms (scienceverse, materials rebuilt; business, creative, music, crossbee do not rebuild byte-identically and are unchanged)
- [ ] Az: the controller changes and tag/branch protection listed in docs/PUBLISHING.md
- Licensing findings: excluded by Az; nothing changed
