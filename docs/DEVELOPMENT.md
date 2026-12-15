# Development

## Setup

| Need | For |
| --- | --- |
| JDK 17 or 21 | Kotlin build (Gradle wrapper, 8.10.2, Kotlin 2.1.21; no global Gradle needed) |
| Node 18+ and npm | JS package, CLI tests, `.azp` build |
| Python 3.9+ | Python port and its tests; `pip install build` for the fresh-install check |
| numpy, scipy | only to regenerate `data/swow/word-vectors.tsv` |

Clone, then:

~~~sh
git clone https://github.com/HereLiesAz/otherwise && cd otherwise
scripts/kotlin-check.sh                        # Kotlin JVM tests, JS and Wasm compile
node scripts/build-engine.mjs                  # copy the compiled engine into js/engine (gitignored)
~~~

`kotlin-check.sh` retries only transient Maven resolution failures (429 and 5xx), up to six times. The JS CLI and `npm test` need `js/engine`, so build it first.

## Tests

~~~sh
scripts/kotlin-check.sh                        # JVM tests (112 on 2026-12-15), including golden parity against tests/fixtures; compiles JS and Wasm
(cd js && npm test)                            # 9 unit tests (selection, feedback)
node js/test/cli.test.mjs                      # CLI regression over rank, prompt, select, swow
python3 -m unittest discover -s python/tests   # 67 tests, 2 skipped (the local workflow is a central tracker)
scripts/verify-fresh-install.sh                # packs each distribution, installs into empty projects, exercises SWOW and idioms
~~~

Counts are those on 2026-12-06 at version 0.2.1. The fresh-install check needs network access for npm and `pip` build isolation and runs the Kotlin and data builds itself.

## Changing the engine

1. Change `kotlin/` or `data/`. Never edit generated output (`js/engine/`, `dist/`, `build/`, data package folders).
2. If the change is intended to move numbers or prompt text, regenerate the matching golden in `tests/fixtures/` and say so in the commit.
3. Port the behavior to `python/otherwise/`. The parity tests (`test_parity.py`, `test_remoteness.py`, `test_word_vectors.py`, `test_prompt_context.py`) fail until Kotlin, Python and the JS CLI agree.
4. Update the docs that name the behavior: this folder, the package READMEs, `skill/SKILL.md`.
5. If you add a feature or change a default, bump the minor in the next release (`version.properties`, `kotlin/build.gradle.kts`, `kotlin/data/build.gradle.kts`, `js/package.json`, `python/pyproject.toml`, `python/otherwise/__init__.py`, `azp/manifest.json` and `scripts/build_data_packages.py` each carry the version and must agree; change them together in one release PR).

Concept ids in `library.tsv` are frozen once released: stored histories refer to them. Library ids use underscores; the encoder reads them as words.

## Builds

~~~sh
python3 scripts/build_skill.py                 # dist/otherwise.skill (runs the Kotlin check and engine build unless --skip-engine)
(cd azp && npm ci && npm run build && npm run verify)   # dist/otherwise-<version>.azp
python3 scripts/build_data_packages.py         # dist/npm/otherwise-data and dist/python/otherwise-engine-data
~~~

Only `dist/otherwise.skill` and `dist/otherwise-<version>.azp` are tracked; `build-dist.yml` rebuilds and commits them to `main` when sources change. The skill builder writes a fixed timestamp and mode, so identical sources give identical bytes. Data package output is not tracked.

Regenerating data (needs the upstream sources, so build-time only): `scripts/build_lexicon.py`, `build_idioms.py`, `build_norms.py`, and `build_word_vectors.py` (`--check` compares with the shipped table). Details in [DATASETS.md](DATASETS.md) and [WORD-VECTORS.md](WORD-VECTORS.md).

## Workflows

Automation is centralized in `HereLiesAz/workflows`. Files under `.github/workflows/` are controller-managed trackers that report central results as commit statuses. Do not add local implementations; request capabilities in `.github/workflow-request.yml`. See `.github/WORKFLOW_POLICY.md`.

## Conventions

- Markdown uses `~~~` for code fences.
- Docs state only what the code does; doc examples are run before they are committed.
- Records of decisions live in `tasks/` and in [NOTICE.md](../NOTICE.md) (licensing).

## Intent discovery tests

The counts above describe the earlier 0.2.1 snapshot. Intent discovery adds common Kotlin tests (`IntentTest`), Python parity cases (`test_intent.py`), and a compiled-JS/CLI regression (`js/test/intent.test.mjs`). Run the existing full suite, building the JS engine before `npm test`. The planning model and protocol are documented in [INTENT-DISCOVERY.md](INTENT-DISCOVERY.md). Keep the new planner independent of the existing ranking and prompt goldens.
