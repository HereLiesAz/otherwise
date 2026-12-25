# otherwise-engine (Python)

Dependency-free (standard library only, Python >= 3.9) port of the Kotlin `otherwise` module behind
the otherwise skill: bisociative ranking of concept pairs, word-association (SWOW) remoteness, and
provider-neutral synthesis prompts. Numbers and prompt text match the Kotlin and JS runtimes (see Tests).

Remoteness is lay word association and novelty is observed rarity. Both are evidence for a candidate
analogy, never proof that it is valid. The package makes no network requests.

## Install

~~~sh
pip install -e ./python        # from a checkout, repository root; editable, so the data comes from the checkout's data/
python3 -m otherwise --help   # or: otherwise-engine --help
~~~

Tutorial and reference: [docs/USAGE.md](../docs/USAGE.md). How the ranking works: [docs/HOW-IT-WORKS.md](../docs/HOW-IT-WORKS.md).

or run in place with `PYTHONPATH=python`.

Neither package is on PyPI yet, and `otherwise-engine` depends on `otherwise-engine-data`. Build that wheel first with `python3 scripts/build_data_packages.py` (output under `dist/python/`) and install it, or add `--no-deps` to the editable install.

## Data

An installed `otherwise-engine` brings the data with it, SWOW and the idioms included. `otherwise-engine-data` (library, lexicon, norms, idioms, vectors and the SWOW association graph) is a hard dependency; its files keep their own licences. **SWOW is CC BY-NC-ND 3.0, non-commercial**, so the package as a whole is non-commercial.

The loader searches the folder given to `DataDir(path)`, else the env var `OTHERWISE_DATA` (either is used alone), then the
installed data packages, then the repository's `data/`. A missing file raises `DataFileNotFoundError` naming the file.
See the repository NOTICE.md for the terms of SWOW, WordNet, VerbNet, IdiomKB and wordfreq. The code is MIT.

## Library use

~~~python
from otherwise import (DataDir, build_graph, NodeRole, SynthesisMode, synthesis_prompt,
                                  BisociativeGraph, ConceptNode, rank_associations, AssociationIndex)

data = DataDir()                                   # OTHERWISE_DATA or <repo>/data
rows = data.library_rows()                         # validated concept rows
graph = build_graph(rows)                          # BisociativeGraph
gaps = graph.find_structural_gaps("surge_then_lull", NodeRole.DOMAIN_VEHICLE, top_k=3)

# Remoteness from SWOW word associations, blended into novelty:
index = data.association_index()
words = "\n".join(f"{k}\t{v}" for k, v in data.swow_words().items())
costs = index.costs(words, rows)                   # "anchor<TAB>remote<TAB>cost" lines
for line in rank_associations(rows, [], remoteness=costs, remoteness_weight=0.25)[:3]:
    print(line)                                    # anchor, remote, novelty, observed, bridges, cosine, cost

print(index.path("wave", "forest"))                # hops<TAB>cost<TAB>chain

# Prompt with mechanism meanings, lexical material and idioms:
print(synthesis_prompt(gaps[0], SynthesisMode.CREATIVE_WRITING, context=data.prompt_context()))
~~~

`SynthesisMode.IMAGE_PREMISE` gets mechanism meanings only (no lexical words, no idioms).

Mirrors of the Kotlin/JS exports (snake_case): `parse_concept_rows`, `rank_associations`,
`synthesis_instruction_for`, `image_synthesis_instruction`, `synthesis_prompt_for`,
`synthesis_context_for`, `synthesis_prompt_with_context`, `AssociationIndex` (`words`, `costs`, `path`,
`near`, `cosine`). Core classes: `BisociativeGraph` (`add_node`, `add_edge`, `link_mechanism`,
`set_associative_cost`, `ingest_text`, `detect_communities`, `find_structural_gaps`, `export_to_gexf`),
`AssociationGraph`, `PromptContext`, `ConceptNode`, `StructuralGap`.

## Command line

~~~sh
# rank: stdin JSON {"rows": [...], "observations": [...], "embeddings": [...], "words": {id: cue}}
echo '{}' | python3 -m otherwise rank --library --anchors surge_then_lull --swow --remote-weight 0.25
# prompt: MODE ANCHOR REMOTE "bridge1|bridge2" [DEVICE] [--norms FILE | --bundled-norms] [--idiom-min X]
python3 -m otherwise prompt CREATIVE_WRITING surge_then_lull mast_seeding "buffering|threshold"
~~~

`rank` options: `--library`, `--anchors a,b`, `--no-vectors` (bundled MiniLM vectors are on by default), `--no-word-vectors` (SWOW-derived word vectors are on by default and decide the cosine term for pairs whose concepts both have a cue word; MiniLM is the fallback), `--swow [DIR]` (adds hops and cost columns), `--remote-weight W`,
`--history FILE`, `--keep-bundled-vectors` (supplied `embeddings` otherwise replace the bundled ones), `--secondary DIR`, `--no-secondary`, `--secondary-limit N`, `--secondary-pairs N` (research evidence for the top `N` pairs; default 20, `0` = all). Global `--data DIR` selects the data directory. Errors print `otherwise: ...` to stderr and exit 1.

## Tests

~~~sh
python3 -m unittest discover -s python/tests      # from the repository root
~~~

Includes the Kotlin commonTest cases and golden parity against `tests/fixtures` (library ranking to 1e-9,
SWOW paths, prompt text).

## Intent discovery

`plan_intent(axes, options, comparisons, events)` replays a task-local intent graph and returns a decision plan, evidence and ranked controlled comparisons. The `python -m otherwise intent` CLI accepts the same arrays in a JSON object on stdin. It is local, does not call a model or alter a baseline, and does not change ordinary analogy ranking. See [the row contract and example](../docs/INTENT-DISCOVERY.md).
