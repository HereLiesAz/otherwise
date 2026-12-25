# Lessons

- The engine has no image-generator-specific prompts and no app-specific catalog; those belong to Infinite Prompts. It does carry the `IMAGE_PREMISE` mode (mechanism meanings only), added at Az's request 2026-12-05 after the original three-mode export scope.
- Names are plain "otherwise": `@hereliesaz/otherwise`, `com.hereliesaz:otherwise`, PyPI `otherwise-engine` (import `otherwise`). No "creativity" suffix. No Maven Central.
- This repository is the source of the engine; Infinite Prompts consumes it later, only under a separate Az-approved plan.
- Infinite Prompts has no pure-JS graph engine in its history. "The original JS" is the PWA's selection and feedback layer over compiled Kotlin.
- Data licenses are kept intact, SWOW and IdiomKB included, at Az's decision (docs/DATASETS.md).
- Crawls on GitLab are never cancelled for newer commits or pipelines (`workflow:auto_cancel: none`). When a job fails, find the root cause, fix it through a GitHub PR, and rerun the job. Do not leave a failed crawl for a person to restart.
- Collectors keep everything they find. Noise (off-topic pages, loose category members, weak matches) is filtered afterward on the graphs, never at collection time (Az, 2026-12-13).
- Run a new collector against its live API before relying on it: Crossref rejected `select=language`, and DOAJ rejected `sort=id`, stores language as `EN`, caps pages at 50 and has DOI-less old records. Offline tests with injected fakes did not catch any of this.
- The GitHub Actions runner takes at most 64 arguments per script; split long `--scope` lists into batches of 30.
- Tests that read `rank` output must pass `--no-secondary`: with `research/corpora/derived` in the checkout the CLI appends an evidence section by default (js/test/cli.test.mjs broke when the derived graphs landed).
- The Kotlin module is the source of truth; run `scripts/kotlin-check.sh`, then `node scripts/build-engine.mjs` before the JS tests, since `js/engine` is generated and absent from a fresh checkout.

- A test that mocks away the wait, or generates a script it never checks ran, can pass with the guard removed. Assert the script got as far as the thing being guarded (2026-12-25).
- In a central run `GITHUB_REF_NAME` is the controller's ref; the released tag is `TARGET_REF_NAME` (2026-12-25).
