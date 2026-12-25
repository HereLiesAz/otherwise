# @hereliesaz/otherwise

The otherwise engine for JavaScript. The ranking and prompt builders are the Kotlin engine compiled to an ES module (`engine/`); `src/selection.mjs` and `src/feedback.mjs` are the original Infinite Prompts PWA's JS layer (least-used pair selection, history, reversible votes). There is deliberately no second JS graph algorithm.

Tutorial and reference: [docs/USAGE.md](../docs/USAGE.md). How the ranking works: [docs/HOW-IT-WORKS.md](../docs/HOW-IT-WORKS.md).

Node 18.19 or newer. One install brings everything, SWOW and the idioms included:

~~~sh
npm install @hereliesaz/otherwise
~~~

`@hereliesaz/otherwise-data` (library, lexicon, norms, idioms, vectors and the SWOW association graph) is a hard dependency and installs automatically. Its files keep their own licenses, and **the SWOW graph in it is CC BY-NC-ND 3.0, non-commercial**, so the package as a whole is non-commercial. See NOTICE.md.

Or set `OTHERWISE_DATA` to a folder with `core/ norms/ idioms/ vectors/ swow/`.

## Library

~~~js
import { rankAssociations, synthesisPromptWithContext, dataText,
         selectAssociation, rememberAssociation, parseRanked } from '@hereliesaz/otherwise';

const rows = [
  'signups\tPROBLEM_TENSION\tvolunteering\tthreshold|buffering',
  ...dataText('core/library.tsv').split('\n').filter((l) => l && !l.startsWith('#')),
];
const ranked = parseRanked(rankAssociations(rows, []));          // [{anchor, remote, novelty, observed, bridges}]
const pick = selectAssociation(ranked.filter((g) => g.anchor === 'signups'), [], [], Math.random);
const prompt = synthesisPromptWithContext(pick.anchor, pick.remote, pick.bridges.join('|'), 'PROBLEM_SOLVING',
  'chiasmus', dataText('core/definitions.tsv'), dataText('core/lexicon.tsv'), '', '');
~~~

Rows are `id<TAB>ROLE<TAB>domain<TAB>bridge1|bridge2` with roles `PROBLEM_TENSION`, `DOMAIN_VEHICLE`, `MECHANISM_BRIDGE`. Modes: `PROBLEM_SOLVING`, `RHETORICAL_REFRAME`, `CREATIVE_WRITING`, `IMAGE_PREMISE` (mechanism meanings only; `imageSynthesisInstruction()` returns its instruction). Record a pair only after a premise was written from it (`rememberAssociation`); pass the history back as observations so reused pairs are penalized.

## CLI

~~~sh
echo '{"rows":["signups\tPROBLEM_TENSION\tvolunteering\tsynchronization|buffering"]}' \
  | npx otherwise rank --library --anchors signups --swow
npx otherwise rank --prompt CREATIVE_WRITING surge_then_lull mast_seeding "friction|threshold"
npx otherwise select pick --history h.json --ratings r.json < ranked.tsv
npx otherwise swow path bundled surge_then_lull mast_seeding
npx otherwise secondary research/corpora/derived wave echo --bridge
~~~

`rank` flags: `--library`, `--anchors a,b`, `--no-vectors` (bundled MiniLM vectors are on by default), `--no-word-vectors` (SWOW-derived word vectors are on by default and decide the cosine term for pairs whose concepts both have a cue word; MiniLM is the fallback), `--history FILE`, `--swow [DIR]`, `--remote-weight W`; prompt flags: `--norms FILE`, `--idiom-min X`. Research evidence is returned by default: after the ranked rows, a `#evidence` line and one JSON object per ranked pair, from the graphs bundled in the data package; the ranked rows are unchanged. `--no-secondary` leaves it out, `--secondary DIR` reads another directory, `--secondary-json FILE` also writes it to a file, `--secondary-limit N` sets items per field, `--secondary-pairs N` how many pairs, best first, get evidence (default 20, `0` = all). Supplied `embeddings` replace the bundled vectors unless `--keep-bundled-vectors`. Run `npx otherwise` for the command list.

## Secondary research evidence

`otherwise secondary DIR TERM...` (and `SecondaryGraph` from `@hereliesaz/otherwise/secondary`) reads the graphs materialized by `research/corpora/corpus_graph.py` and reports, per field, a term's observed document frequency, strongest context terms and most similar terms; `--bridge` with two terms reports the context they share inside each field. Evidence is co-occurrence only: it never alters ranks, asserts no mechanism, caps every field at the same quota, and compares vectors only inside their own context space. Benchmark and archive-catalogue fields are excluded. The graphs carry noncommercial research terms and are not bundled; pass the directory explicitly. Behavior matches `python/otherwise/secondary.py`.

## Tests

`npm test` runs selection, feedback and compiled intent/CLI regression tests; `node test/cli.test.mjs` runs the CLI regression. The engine must be built first (`node ../scripts/build-engine.mjs`, which `prepack` does).

License: MIT (code). Data licenses: see the data packages and the repository NOTICE.md.

## Intent discovery

`intentPlan(axes, options, comparisons, events)` replays a task-local intent graph and returns a decision plan, evidence and ranked controlled comparisons. The `otherwise intent` CLI accepts the same arrays in a JSON object on stdin. It is local, does not call a model or alter a baseline, and does not change ordinary analogy ranking. See [the row contract and example](../docs/INTENT-DISCOVERY.md).
