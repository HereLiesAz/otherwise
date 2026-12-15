# otherwise
[![](https://jitpack.io/v/HereLiesAz/otherwise.svg)](https://jitpack.io/#HereLiesAz/otherwise)

**Make AI fight the slop for you.**

AI can mistake dissatisfaction for direction, making increasingly specific decisions without knowing what the user wants. otherwise finds unexpected connections and helps discover which possibilities serve the user's intent. See [AI Slop: 42 and the Monty Hall Paradox](docs/AI-SLOP-42-AND-THE-MONTY-HALL-PARADOX.md).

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

### Call and return

The first call returns ranked candidates (stdout, first three lines; the columns are anchor, remote, novelty, observed, bridges, cosine, tab-separated):

~~~
signups	air_traffic_control	1.7	0	buffering|synchronization
signups	mast_seeding	1.7	0	buffering|synchronization
signups	bee_swarm_decision	1.6	0	synchronization
~~~

The second call returns a prompt (first four of its twelve lines):

~~~
Convey the anchor indirectly through the remote domain's mechanics and sensory vocabulary. Avoid direct emotional synonyms and stock imagery; use subtext.
Anchor: surge_then_lull
Remote domain: mast_seeding
Shared mechanisms: buffering; threshold
~~~

The JS CLI is the same: `npx otherwise rank ...`, `npx otherwise rank --prompt ...`. More in [docs/USAGE.md](docs/USAGE.md).

## How it works, in short

1. **Concepts are typed.** `PROBLEM_TENSION` (what is stuck), `DOMAIN_VEHICLE` (a field to borrow from) and `MECHANISM_BRIDGE` (an abstract mechanism such as threshold or buffering). Tensions and vehicles list the bridges they share. The bundled library has 60 tensions, 167 vehicles and 160 mechanisms.
2. **Pairs need a bridge.** A tension and a vehicle are candidates only if they share at least one declared mechanism and sit in different domains.
3. **Novelty scores each pair.** Rarity of past use, cross-domain separation, semantic distance (SWOW word vectors, else MiniLM) and the number of shared bridges. Optional word-association remoteness is blended in.
4. **Selection spreads use.** Least-used pairs first, nudged by your votes, with one pick in five uniform.
5. **Prompts carry the evidence.** One instruction per mode plus the pair, the mechanisms and reference blocks. You, or your model, do the synthesis.

The full account, with the formulas, is in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Discovering intent

The optional intent planner keeps the original, separates explicit direction from dissatisfaction, and ranks controlled comparisons by what the user's response could teach us. Preferences remain contextual and revisable; only explicit acceptance changes the baseline. Run `otherwise intent` with a session JSON object, or use `Intent.plan`, `intentPlan`, or `plan_intent`. See [the blueprint and row contract](docs/INTENT-DISCOVERY.md). The ordinary ranking and synthesis APIs remain unchanged.

## Cross-domain research

The separate [research corpora](research/corpora/README.md) contain source-backed document-title lists, a scholarly field/subfield hierarchy, and cross-field term frequencies. They are experimental research data, not automatically loaded or distributed by the runtime. See the [source register](research/corpora/SOURCES.md) for coverage, limitations and licences.

## Data and licenses

The engine code is MIT. Data keeps its own terms. Read [NOTICE.md](NOTICE.md) and [docs/DATASETS.md](docs/DATASETS.md) before redistributing.

One data package per registry, `@hereliesaz/otherwise-data` (npm) and `otherwise-engine-data` (PyPI), carries the library, WordNet/VerbNet lexicon, CC BY-SA norms, IdiomKB idioms, MiniLM vectors and the SWOW graph. The package license is mixed. Published at the owner's decision with every attribution kept. `scripts/verify-fresh-install.sh` checks fresh installs.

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
docs/            HOW-IT-WORKS, USAGE, DEVELOPMENT, DATASETS, WORD-VECTORS, SYNC, PUBLISHING, AZP, AI-SLOP-42-AND-THE-MONTY-HALL-PARADOX, INTENT-DISCOVERY
~~~

## Develop

The engine has one implementation (Kotlin). JS runs it compiled; Python is a port held to it by shared golden files. Setup, tests and the change workflow are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Releasing is in [docs/PUBLISHING.md](docs/PUBLISHING.md). Source-of-truth rules and the relationship to Infinite Prompts are in [docs/SYNC.md](docs/SYNC.md).

