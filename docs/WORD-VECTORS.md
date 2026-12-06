# SWOW-derived word vectors

Status: **on by default in the CLIs and the skill; `--no-word-vectors` turns it off.** Default scores change: every pair whose two concepts have a cue word now takes its cosine distance from these vectors instead of MiniLM (library APIs stay as they were: they use word vectors only when you give them some). Shipped in 0.2.0 (minor bump); the registries do not list the packages yet (see [PUBLISHING.md](PUBLISHING.md)). Anyone who stored or compared rankings should expect different orders.

## What it is

`data/swow/word-vectors.tsv` holds one 128-integer vector for each of the 24,907 words in `data/swow/edges.tsv`. They are computed by `scripts/build_word_vectors.py`:

~~~text
edges (R123 strength, both directions summed)
  -> PPMI with context smoothing 0.75
  -> truncated SVD, 128 dimensions, rows scaled by singular values^0.5
  -> L2-normalize -> quantize to int8 on one global scale
~~~

Cosine of two rows ranks how alike two words are by how people associate to them. The engines only read the table and take cosines (Kotlin `WordVectors`, Python `WordVectors`, JS `WordVectorIndex`); they need no linear algebra. The build is deterministic (fixed ARPACK start vector and component signs; `--check` rebuilds in memory and compares, tolerance one integer for BLAS differences). Size: 9.8 MB, 3.3 MB gzipped, inside the data package, in `swow/`. It is derived data and is described as such in [NOTICE.md](../NOTICE.md).

## How the engine uses it

The CLIs (`python -m otherwise rank`, `rank.mjs` and so the skill) load the table by default. `ConceptNode` gains an optional `wordVector` for library callers. For a pair with word vectors on both sides, the semantic distance (the cosine term in novelty) comes from them. Any other pair uses the encoder embedding as before, and a pair with neither has no distance (unknown, never zero). So the MiniLM vectors stay the fallback and the complement, not something replaced. With no word vectors supplied (library callers who pass none, or `--no-word-vectors`), scores are bit-for-bit what they were. If a data directory has no `swow/word-vectors.tsv`, the CLIs say so on stderr and fall back to MiniLM only. `--no-vectors` turns off MiniLM alone: pairs then keep their word-vector distance and the rare pair without cue words has none. Concepts get a vector through their cue word (`core/swow-words.tsv`, or `"words"` in the input): 227 library concepts have a cue word and all 227 are in the table.

Distance scales are close enough to mix: over concept pairs, word-vector distance has mean 0.97 and sd 0.11, MiniLM 0.90 and 0.09.

## Remoteness without counting SWOW twice

`--remote-weight W` adds `W x remoteness`, where remoteness is the SWOW path cost scaled 0 to 1 between the 10th and 90th percentile of a tension's candidates. Word vectors already carry SWOW into the cosine term, and the two signals correlate (rho 0.36), so adding both in full would pay twice for the same graph. The rule: **SWOW counts once per pair.**

- A pair whose distance came from word vectors gets only the remoteness its cost shows beyond its word-vector distance: `W x max(0, scaled cost - scaled word-vector distance)`, the distance scaled the same way (10th to 90th percentile over those candidates). If the vectors already place it far, the extra bonus is 0; if the path cost says it is more remote than the vectors do, the difference is added.
- Any other pair (no word vector, so SWOW has not been counted) keeps the full `W x scaled cost`, exactly as before.
- Weight 0, the default, adds nothing, as before. `--no-word-vectors` restores the old remote-weight arithmetic exactly.

Why a residual and not "apply the weight only to pairs without vectors": that would make `--remote-weight` do nothing for the whole library by default. Why not halve the weight: an arbitrary constant with no basis. The residual keeps the flag meaningful and has no tuning knob. On the recorded golden, 15 of the 24 top pairs get no bonus and the rest get part of it. `tests/fixtures/word-vectors-remote-golden.tsv` pins it across Kotlin, Python and JS.

## Results

Reproduce with `python3 -I scripts/compare_word_vectors.py --benchmarks DIR` (benchmark files are evaluation data and are not in this repository).

**Against human similarity ratings** (Spearman; pairs in vocabulary in brackets). The response-cosine and path-cost columns are the signals the engine already had.

| set | word vectors | raw response cosine | path cost |
|---|---|---|---|
| SimLex-999 | **0.664** (992) | 0.499 (989) | 0.590 (992) |
| WordSim-353 | **0.778** (313) | 0.619 (303) | 0.776 (313) |
| MEN | **0.824** (2931) | 0.739 (2879) | 0.778 (2931) |

Dimension and weighting were chosen on these same three sets (64, 128, 256 dimensions; R123 vs R1 strengths; exponent 0 vs 0.5). Differences between choices were a few points, so the numbers are not overfitted in any way that matters, but they are not a blind test either.

**On the library's 60 tensions x 167 vehicles (10,020 pairs)**

| | word vectors | MiniLM | path cost | response cosine |
|---|---|---|---|---|
| pairs with a value | 10,020 | 10,020 | 10,020 | 8,550 |

| a vs b | Spearman | top-100 remote pairs shared | top-500 shared | mean of each tension's top 5 shared |
|---|---|---|---|---|
| word vectors vs MiniLM | 0.124 | 0 | 24 | 0.20 / 5 |
| word vectors vs path cost | 0.364 | 4 | 69 | 0.47 / 5 |
| MiniLM vs path cost | 0.095 | 1 | 44 | 0.35 / 5 |

## Reading it

- **Coverage.** Word vectors give a distance for every pair with cue words, including the 15% of pairs where the raw response cosine is undefined because a word is not a cue in the pruned graph.
- **Quality as word similarity.** Better than both existing association signals on all three human rating sets, by 4 to 17 points on SimLex.
- **Agreement with MiniLM is near zero.** MiniLM here encodes the concept id as text ("ant foraging"); the word vectors encode the single cue word that stands in for it through association. They rank different pairs as distant (no overlap in the top 100). That makes them a real complement, and it also means this comparison cannot say which is better for the engine's purpose. There is no ground truth for "remote but a valid analogy" in this repository, and nothing here supplies one.
- **Not independent of the remoteness signal.** Path cost and the word vectors both come from the same SWOW graph (rho 0.36). Turning on `--word-vectors` together with `--remote-weight` counts SWOW twice, in different ways.
- **MiniLM at word level was not measured.** The bundled MiniLM vectors cover concept ids, not arbitrary words, and the model could not be downloaded in the build environment, so there is no MiniLM row in the human-ratings table.

## Verdict

The vectors are a better, fuller association-based word similarity than what the engine had, at a cost of 3.3 MB in a package that is already non-commercial. Whether using them in ranking produces better analogies is untested; that needs human judgment of ranked pairs, not another correlation. So the default was a call made on the evidence above (better word similarity, full coverage, a real complement), not on proof that rankings improved; `--no-word-vectors` is the way back.

## Parity tests

`tests/fixtures/word-vectors-golden.tsv` (40 word-pair cosines computed by numpy, independent of the engines) is checked by Kotlin and Python. `tests/fixtures/word-vectors-ranking-golden.tsv` (top 8 per anchor for three tensions, recorded from the Python engine) and `word-vectors-remote-golden.tsv` (the same with `--remote-weight 0.25`) are checked by Kotlin, Python and the JS CLI to 1e-9.
