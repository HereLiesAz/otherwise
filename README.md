# otherwise

**Make AI fight the slop for you.**

Slop is the first, most average idea. otherwise finds the unexpected connection between a problem and a distant domain, and says why it might hold.

You give it a tension ("signups spike, then stall"). It ranks candidate vehicles from other fields ("mast seeding", "option expiry") by how much structure they share with it and how far apart they sit, then builds a provider-neutral prompt that asks a model to turn the pair into a solution, a reframe, a story premise or an image premise. It runs locally, calls no network service and no model, and is deterministic.

Novelty and remoteness are evidence for a candidate analogy, not proof that it holds. A shared word is not a mechanism.

## Install

| Target | Install | Docs |
| --- | --- | --- |
| npm (Node 18+) | `npm install @hereliesaz/otherwise` | [js/README.md](js/README.md) |
| PyPI (Python 3.9+, no dependencies beyond the data package) | `pip install otherwise-engine` (import `otherwise`) | [python/README.md](python/README.md) |
| Kotlin Multiplatform (jvm, js, wasmJs) | `com.hereliesaz:otherwise` via JitPack or GitHub Packages | [kotlin/README.md](kotlin/README.md) |
| Claude skill | `dist/otherwise.skill` | [skill/SKILL.md](skill/SKILL.md) |
| `.azp` package | `dist/otherwise-<version>.azp` | [docs/AZP.md](docs/AZP.md) |

Registry status: as of 2026-12-06 `@hereliesaz/otherwise` and `otherwise-engine` are not on npm or PyPI; tag `v0.2.0` exists on GitHub. Until a release lands, install from a checkout (below). See [docs/PUBLISHING.md](docs/PUBLISHING.md).

Every install brings its data with it, so the SWOW and idiom paths work out of the box. That makes an installed bundle non-commercial; see [Data and licenses](#data-and-licenses).

## Quickstart

From a checkout, Python needs no build:

~~~sh
echo '{"rows":["signups\tPROBLEM_TENSION\tvolunteering\tsynchronization|buffering"]}' \
  | PYTHONPATH=python python3 -m otherwise rank --library --anchors signups
~~~

Each output line is `anchor<TAB>remote<TAB>novelty<TAB>observed<TAB>bridges<TAB>cosine`. Take a pair, then build the prompt for it:

~~~sh
PYTHONPATH=python python3 -m otherwise prompt CREATIVE_WRITING surge_then_lull mast_seeding "buffering|threshold"
~~~

The output is the mode's instruction, the anchor, the remote domain, the shared mechanisms, and reference blocks (mechanism meanings, WordNet and VerbNet vocabulary, idioms). Send it to the model you choose. The package never does.

The JS CLI is the same: `npx otherwise rank ...`, `npx otherwise rank --prompt ...`. More in [docs/USAGE.md](docs/USAGE.md).

## How it works, in short

1. **Concepts are typed.** `PROBLEM_TENSION` (what is stuck), `DOMAIN_VEHICLE` (a field to borrow from) and `MECHANISM_BRIDGE` (an abstract mechanism such as threshold or buffering). Tensions and vehicles list the bridges they share. The bundled library has 60 tensions, 167 vehicles and 160 mechanisms.
2. **Pairs need a bridge.** A tension and a vehicle are candidates only if they share at least one declared mechanism and sit in different domains.
3. **Novelty scores each pair.** Rarity of past use, cross-domain separation, semantic distance (SWOW word vectors, else MiniLM) and the number of shared bridges. Optional word-association remoteness is blended in.
4. **Selection spreads use.** Least-used pairs first, nudged by your votes, with one pick in five uniform.
5. **Prompts carry the evidence.** One instruction per mode plus the pair, the mechanisms and reference blocks. You, or your model, do the synthesis.

The full account, with the formulas, is in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Data and licenses

The engine code is MIT. Data keeps its own terms. Read [NOTICE.md](NOTICE.md) and [docs/DATASETS.md](docs/DATASETS.md) before redistributing.

One data package per registry, `@hereliesaz/otherwise-data` (npm) and `otherwise-engine-data` (PyPI), carries the library, WordNet/VerbNet lexicon, CC BY-SA norms, IdiomKB idioms, MiniLM vectors and the SWOW graph. The package license is mixed. **The SWOW files are CC BY-NC-ND 3.0, non-commercial**, so an installed bundle is non-commercial. SWOW is its own data directory (`data/swow/`) and its own license text, so it can be told apart, but it is not a separate package: 0.2.1 folded the `-swow` packages in. Every distribution ships it (npm and PyPI hard-depend on the data package, the JVM artifact depends on `com.hereliesaz:otherwise-data`, the skill and `.azp` bundle the files). Published at the owner's decision with every attribution kept. `scripts/verify-fresh-install.sh` checks fresh installs.

## Layout

~~~
kotlin/          KMP library and tests (JVM tests read ../data and ../tests/fixtures)
js/              npm package: bin/ CLI, src/ selection and data lookup, engine/ (generated), test/
python/          pure-Python port, tests/
skill/           SKILL.md for the generated skill
azp/             .azp package source
data/            core/ norms/ idioms/ vectors/ swow/
LICENSES/        license texts for the data
tests/fixtures/  golden outputs shared by Kotlin, JS and Python
scripts/         builds: engine, skill, data packages, dataset regeneration, publishing
dist/            generated skill and .azp, committed by CI on every push to main
docs/            HOW-IT-WORKS, USAGE, DEVELOPMENT, DATASETS, WORD-VECTORS, SYNC, PUBLISHING, AZP
~~~

## Develop

The engine has one implementation (Kotlin). JS runs it compiled; Python is a port held to it by shared golden files. Setup, tests and the change workflow are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Releasing is in [docs/PUBLISHING.md](docs/PUBLISHING.md). Source-of-truth rules and the relationship to Infinite Prompts are in [docs/SYNC.md](docs/SYNC.md).

Automation comes from the central `HereLiesAz/workflows` catalog (see `.github/workflow-request.yml`). Local files in `.github/workflows/` are controller-managed trackers that point at the central runs. `build-dist.yml` rebuilds `dist/otherwise.skill` and `dist/otherwise-<version>.azp` from tracked sources on every push to `main` and commits them (`[skip ci]`, no force, only when the bytes change). Do not edit or force-add them.
