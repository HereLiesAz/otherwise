# otherwise

The otherwise engine: rank structural-gap pairs between a problem and a distant domain, using a typed concept graph (tensions, domain vehicles, shared mechanisms), MiniLM vectors (on by default), word-association remoteness (SWOW), and provider-neutral synthesis prompts for problem solving, rhetorical reframing, creative writing and image premises (mechanism meanings only). It runs locally and never calls a network service or a model. It is the source of truth for the engine; Infinite Prompts consumes it.

Novelty and remoteness are evidence for a candidate analogy, not proof that it holds. A shared word is not a mechanism.

| Target | Where | Name |
| --- | --- | --- |
| Kotlin Multiplatform (jvm, js, wasmJs) | [kotlin/](kotlin/README.md) | `com.hereliesaz:otherwise` |
| npm (compiled engine plus the Infinite Prompts PWA's selection layer, CLI) | [js/](js/README.md) | `@hereliesaz/otherwise` |
| Python (standard library only) | [python/](python/README.md) | `otherwise-engine`, import `otherwise` |
| Claude skill | [skill/](skill/SKILL.md), built by `scripts/build_skill.py` | `otherwise.skill` |
| `.azp` package for the azphalt store | [docs/AZP.md](docs/AZP.md) | pending the format spec |

The engine has one implementation (Kotlin). JS runs it compiled; Python is a port held to it by shared golden files in `tests/fixtures/`.

## Data and licenses

Data is separate from code and keeps its own terms. Read [NOTICE.md](NOTICE.md) and [docs/DATASETS.md](docs/DATASETS.md) before redistributing. In short: the engine is MIT; `@hereliesaz/otherwise-data` carries the library, WordNet/VerbNet lexicon, CC BY-SA norms, IdiomKB idioms and the SWOW graph (**CC BY-NC-ND 3.0, non-commercial**, per file; the package license is a mixed one, see NOTICE.md). Every distribution ships it and installs it automatically (npm and PyPI hard-depend on them, the JVM artifact depends on `com.hereliesaz:otherwise-data`, the skill and `.azp` bundle the files), so an installed bundle is non-commercial. Published at the owner's decision with every attribution kept. `scripts/verify-fresh-install.sh` checks it.

## Layout

~~~
kotlin/          KMP library and tests (JVM tests read ../data and ../tests/fixtures)
js/              npm package: bin/ CLI, src/ selection and data lookup, engine/ (generated), test/
python/          pure-Python port, tests/
skill/           SKILL.md for the generated skill
data/            core/ norms/ idioms/ vectors/ swow/
LICENSES/        license texts for the data
tests/fixtures/  golden outputs shared by Kotlin, JS and Python
scripts/         builds: engine, skill, data packages, dataset regeneration
docs/            DATASETS.md, SYNC.md, PUBLISHING.md, AZP.md
~~~

## Build and test

~~~sh
scripts/kotlin-check.sh                        # Kotlin tests (31), JS and Wasm compile; retries transient Maven 429s
node scripts/build-engine.mjs                  # copy the compiled engine into js/engine
(cd js && npm test)                            # 9 unit tests; CLI regression runs via node js/test/cli.test.mjs
python3 -m unittest discover -s python/tests   # 41 tests
python3 scripts/build_skill.py                 # dist/otherwise.skill (then `cd azp && npm ci && npm run build` for dist/otherwise-<version>.azp)
python3 scripts/build_data_packages.py         # dist/ data packages (npm and PyPI)
~~~

Automation comes from the central `HereLiesAz/workflows` catalog (see `.github/workflow-request.yml`); the one local workflow, `.github/workflows/build-dist.yml`, rebuilds `dist/otherwise.skill` and `dist/otherwise-<version>.azp` from tracked sources on every push to `main` and commits them (`[skip ci]`, no force, only when the bytes change). Do not edit or force-add them.
