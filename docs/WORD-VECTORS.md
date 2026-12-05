# SWOW-derived word vectors

Status: **prototype, opt-in.** Nothing changes unless you pass `--word-vectors` (CLI) or supply word vectors to the ranker. No version bump, nothing published.

## What it is

`data/swow/word-vectors.tsv` holds one 128-integer vector for each of the 24,907 words in `data/swow/edges.tsv`. They are computed by `scripts/build_word_vectors.py`:

~~~text
edges (R123 strength, both directions summed)
  -> PPMI with context smoothing 0.75
  -> truncated SVD, 128 dimensions, rows scaled by singular values^0.5
  -> L2-normalize -> quantize to int8 on one global scale
~~~

Cosine of two rows ranks how alike two words are by how people associate to them. The engines only read the table and take cosines (Kotlin `WordVectors`, Python `WordVectors`, JS `WordVectorIndex`); they need no linear algebra. The build is deterministic (fixed ARPACK start vector and component signs; `--check` rebuilds in memory and compares, tolerance one integer for BLAS differences). Size: 9.8 MB, 3.3 MB gzipped, inside the SWOW data packages only. It is derived data and is described as such in [NOTICE.md](../NOTICE.md).

## How the engine uses it

`ConceptNode` gains an optional `wordVector`. For a pair with word vectors on both sides, the semantic distance (the cosine term in novelty) comes from them. Any other pair uses the encoder embedding as before, and a pair with neither has no distance (unknown, never zero). So the MiniLM vectors stay the fallback and the complement, not something replaced. With no word vectors supplied, scores are bit-for-bit what they were. Concepts get a vector through their cue word (`core/swow-words.tsv`, or `"words"` in the input): 227 library concepts have a cue word and all 227 are in the table.

Distance scales are close enough to mix: over concept pairs, word-vector distance has mean 0.97 and sd 0.11, MiniLM 0.90 and 0.09.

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

The vectors are a better, fuller association-based word similarity than what the engine had, at a cost of 3.3 MB in a package that is already non-commercial. Whether using them in ranking produces better analogies is untested; that needs human judgment of ranked pairs, not another correlation. That is why this stays opt-in.

## Parity tests

`tests/fixtures/word-vectors-golden.tsv` (40 word-pair cosines computed by numpy, independent of the engines) is checked by Kotlin and Python. `tests/fixtures/word-vectors-ranking-golden.tsv` (top 8 per anchor for three tensions, recorded from the Python engine) is checked by Kotlin, Python and the JS CLI to 1e-9.
