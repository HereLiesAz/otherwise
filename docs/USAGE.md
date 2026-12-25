# Using otherwise

A walkthrough of the same task in each runtime: find a distant domain for a problem, pick one, build the prompt, send it to a model of your choice. For the mechanics behind each step see [HOW-IT-WORKS.md](HOW-IT-WORKS.md). For install see the [README](../README.md).

Where an example says `otherwise`, JS users run `npx otherwise`, Python users run `python3 -m otherwise` (or the `otherwise-engine` script), and from a checkout set `PYTHONPATH=python`.

## 1. Describe the problem

One row, four tab-separated fields: `id<TAB>PROBLEM_TENSION<TAB>domain<TAB>bridge1|bridge2`. Choose bridges from the taxonomy in `data/core/concepts.md` (160 mechanisms, among them threshold, feedback_loop, buffering, bottleneck and synchronization). A bridge is a mechanism you judge the problem genuinely has.

~~~text
signups	PROBLEM_TENSION	volunteering	synchronization|buffering
~~~

Or skip it and use a library archetype by id, such as `surge_then_lull` or `echo_chamber` (`data/core/library.tsv`).

## 2. Rank

~~~sh
echo '{"rows":["signups\tPROBLEM_TENSION\tvolunteering\tsynchronization|buffering"]}' \
  | otherwise rank --library --anchors signups
~~~

Write the tabs as `\t` inside JSON. Malformed input exits non-zero with a one-line reason naming the line. Without `--anchors`, every library tension is ranked and the output is long.

Output, best first: `anchor<TAB>remote<TAB>novelty<TAB>observed<TAB>bridges<TAB>cosine`.

Useful flags:

| Flag | Effect |
| --- | --- |
| `--library` | merge the bundled library under your rows (yours win on id) |
| `--anchors a,b` | rank only these tensions |
| `--swow [DIR]` | append `swow_hops` and `swow_cost` (higher cost is more remote) |
| `--remote-weight W` | add `W x remoteness` to novelty; try `0.25`; default `0` |
| `--history FILE` | pairs already used count as observed and are penalized |
| `--no-vectors` | drop the MiniLM cosine |
| `--no-word-vectors` | drop the SWOW word vectors (the pre-0.2.0 scores) |
| `--keep-bundled-vectors` | use the bundled vectors beside your `embeddings` |
| `--secondary-pairs N` | pairs, best first, that get research evidence; default `20`, `0` for all |

Your own vehicles go in as extra rows (`DOMAIN_VEHICLE`). Any bridge you name needs its own `MECHANISM_BRIDGE` row; the CLIs add missing ones and list them on stderr, so check that list for typos. Supply your own vectors as `"embeddings":["id<TAB>v1,v2,..."]` from one real encoder. Never invent vectors. When you supply any, the bundled MiniLM vectors are left out; add `--keep-bundled-vectors` only if yours come from that same encoder.

Research evidence, when available, follows the ranked rows after a `#evidence` line; `select pick` reads up to that line.

## 3. Pick a pair (JS CLI and library)

Take the top line, or let the selection rule spread use across the near-ties:

~~~sh
otherwise rank --library --anchors signups --history h.json < in.json \
  | otherwise select pick --history h.json --ratings r.json
otherwise select record --history h.json --core "the premise you wrote" --anchor signups --remote mast_seeding --bridges "buffering|synchronization"
otherwise select vote --ratings r.json --core "the premise you wrote" --vote 1    # -1 dislikes, 0 clears
~~~

History and ratings are plain JSON files in a place you choose; nothing is kept between runs. Record a pair only after a premise was written from it. The Python CLI has no `select` or `swow` subcommand.

## 4. Build the prompt

~~~sh
otherwise rank --prompt CREATIVE_WRITING signups mast_seeding "buffering|synchronization"
~~~

`MODE` is `PROBLEM_SOLVING`, `RHETORICAL_REFRAME`, `CREATIVE_WRITING` or `IMAGE_PREMISE`. An optional fifth argument sets the rhetorical device (default `chiasmus`). `--norms FILE` (a `word<TAB>number` file; Python also has `--bundled-norms`) puts the most familiar words first. `--idiom-min X` sets the idiom cosine cutoff (default 0.4). The Python CLI spells it `otherwise prompt MODE ...` with the same arguments.

Send the output to your model. The package never does. Treat what comes back as a hypothesis: confirm that the mechanism is real before you present it as fact.

## 5. Inspect remoteness (JS CLI)

~~~sh
otherwise swow path bundled surge_then_lull mast_seeding   # hops, cost, chain of words
otherwise swow near bundled forest 10                      # strongest associates
~~~

Words must be among SWOW's roughly 12,000 cues and their common responses. Only the 20 strongest responses per cue are stored, so "no path" means no path through those edges. To build the graph from full SWOW files you downloaded, see `otherwise swow build` in [skill/SKILL.md](../skill/SKILL.md). `otherwise assoc FILE WORD1 WORD2 ...` reports direct strength and response-vector cosine from a full strength file.

## Library use

### JavaScript

~~~js
import { rankAssociations, synthesisPromptWithContext, dataText,
         selectAssociation, parseRanked } from '@hereliesaz/otherwise';

const rows = [
  'signups\tPROBLEM_TENSION\tvolunteering\tsynchronization|buffering',
  ...dataText('core/library.tsv').split('\n').filter((l) => l && !l.startsWith('#')),
];
const ranked = parseRanked(rankAssociations(rows, []));
const pick = selectAssociation(ranked.filter((g) => g.anchor === 'signups'), [], [], Math.random);
const prompt = synthesisPromptWithContext(pick.anchor, pick.remote, pick.bridges.join('|'),
  'PROBLEM_SOLVING', 'chiasmus', dataText('core/definitions.tsv'), dataText('core/lexicon.tsv'), '', '');
~~~

`rankAssociations(rows, observations, embeddings, remoteness, remotenessWeight, wordVectors)` is the compiled Kotlin function. The CLI wiring for vectors and SWOW is in `js/bin/rank.mjs`. Other exports: `rememberAssociation`, `nextAssociation`, `associationHistory`, `rate`, `loadRatings`, `imageSynthesisInstruction`, `AssociationIndex`, `WordVectorIndex`. Subpaths: `./engine`, `./selection`, `./feedback`, `./data`.

### Python

~~~python
from otherwise import DataDir, build_graph, NodeRole, SynthesisMode, synthesis_prompt

data = DataDir()                                   # OTHERWISE_DATA, installed data, or <repo>/data
graph = build_graph(data.library_rows())
gap = graph.find_structural_gaps("surge_then_lull", NodeRole.DOMAIN_VEHICLE, top_k=3)[0]
print(synthesis_prompt(gap, SynthesisMode.CREATIVE_WRITING, context=data.prompt_context()))
~~~

Remoteness, rank-line output and the rest of the API: [python/README.md](../python/README.md).

### Kotlin

~~~kotlin
import com.hereliesaz.otherwise.*

val graph = BisociativeGraph()
graph.addNode(ConceptNode("loss of trust", NodeRole.PROBLEM_TENSION, "social"))
graph.addNode(ConceptNode("immune tolerance", NodeRole.DOMAIN_VEHICLE, "immunology"))
graph.addNode(ConceptNode("threshold", NodeRole.MECHANISM_BRIDGE))
graph.linkMechanism("loss of trust", "threshold")
graph.linkMechanism("immune tolerance", "threshold")
val gap = graph.findStructuralGaps("loss of trust", NodeRole.DOMAIN_VEHICLE).first()
val prompt = synthesisPrompt(gap, SynthesisMode.PROBLEM_SOLVING)
~~~

An app that builds its own graph (notes, tags as hubs) ranks it in one call, stores the chosen pair as a line, and builds the prompt from that line:

~~~kotlin
val ranked = graph.rankCandidates(CandidateOptions(anchorRole = NodeRole.PROBLEM_TENSION, topK = 5))  // least used first, then novelty
val line = ranked.first().toPairRecord().format()                  // "anchor × remote via hub"
val record = PairLine.parse(line) as PairRecord                    // or NoPair for "none: reason"
val prompt = synthesisPrompt(record, SynthesisMode.CREATIVE_WRITING, PromptOptions(untrustedText = true))
~~~

Details, including bundled data on the JVM, the pair-line format, evidence and mechanism suggestions: [kotlin/README.md](../kotlin/README.md). Without SWOW: [DATASETS.md](DATASETS.md#using-the-engine-without-swow).

## As a Claude skill

`dist/otherwise.skill` is the skill bundle: `SKILL.md`, the compiled engine, `bin/` scripts and all of `data/`. Install it in Claude, then ask for a cross-domain analogy, a reframe of a stuck problem or a story premise. Claude runs `bin/rank.mjs` and `bin/select.mjs` from the skill directory, builds the prompt, and does the synthesis. The full procedure it follows is [skill/SKILL.md](../skill/SKILL.md).

## As an `.azp` package

`dist/otherwise-<version>.azp` wraps the same skill for the azphalt store: a ZIP with `manifest.json` (file digests, SPDX license expression), `LICENSE`, and the skill at `skills/otherwise/`. It is built and verified, not submitted. See [AZP.md](AZP.md).

## Reading the numbers

- Novelty is a heuristic. Higher means rarer, more cross-domain, more semantically distant, more bridges. It is not a probability that the analogy holds.
- Among near-ties, prefer the higher `swow_cost`: a real mechanism between associatively distant concepts is the point.
- Word association measures lay semantic distance, not whether a mechanism is real.
- An empty `cosine` means unknown, not zero.

## Discover intent before revising

For vague dissatisfaction, preserve the baseline and prepare verified contrasts. Use `otherwise intent` (JS or Python) with JSON arrays `axes`, `options`, `comparisons`, `events` on stdin. The engine returns a plan and ranks the experiments; it does not generate or accept replacements. The [intent contract and worked example](INTENT-DISCOVERY.md) describe what each response means and how to preserve prior evidence. Explicit revisions can use the same planner without invoking concept ranking. The ordinary rank, select and prompt commands remain unchanged.
