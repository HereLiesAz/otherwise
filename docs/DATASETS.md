# Datasets

[NOTICE.md](../NOTICE.md) is the authoritative source and license notice for every dataset; this page summarizes status, how each file is used, and the licensing decisions on record. License texts are in [LICENSES/](../LICENSES/).

| File | Origin | Terms | Ships in |
| --- | --- | --- | --- |
| `core/library.tsv` | Authored (160 mechanisms, 60 tensions, 167 domain vehicles) | Project's own, MIT | `otherwise-data` |
| `core/definitions.tsv` | Authored one-line mechanism definitions | Project's own, MIT | `otherwise-data` |
| `core/concepts.md` | Readable taxonomy of the library | Project's own, MIT | `otherwise-data` |
| `core/swow-words.tsv` | Authored cue-word choices mapping concepts to SWOW words | Project's own, MIT | `otherwise-data` |
| `core/lexicon.tsv` | Open English WordNet 2024 (CC BY 4.0, Princeton notice) and VerbNet 3.4 | Attribution required; VerbNet license unconfirmed | `otherwise-data` |
| `norms/norms.tsv` | wordfreq Zipf frequencies, 38,382 words | CC BY-SA 4.0; the file stays under that license | `otherwise-data` |
| `idioms/idioms.tsv` | IdiomKB (4,002 idioms, model-written meanings) plus 12 MAGPIE idioms, with MiniLM cosines to each mechanism | IdiomKB states no license; MAGPIE CC BY 4.0 | `otherwise-data` |
| `vectors/` | all-MiniLM-L6-v2 embeddings of the library's tensions and vehicles | Model Apache-2.0; derived | `otherwise-data` |

| `swow/edges.tsv` | SWOW-EN18, top 20 responses per cue (De Deyne et al. 2019) | **CC BY-NC-ND 3.0, non-commercial** | `otherwise-data` |
| `swow/word-vectors.tsv` | Derived: 128-dimension PPMI + SVD vectors for the 24,907 words of `edges.tsv` (9.8 MB, 3.3 MB gzipped); see [WORD-VECTORS.md](WORD-VECTORS.md) | Derived data, same terms and position as `edges.tsv` | `otherwise-data` |

`evidence/` (observed term graphs and sparse vectors from the research corpora, no text) is in the data packages and the Python and JS `rank` commands return it by default after the ranked rows. Runs listed in `research/corpora/derived-superseded.txt` (a newer run replaced them) are left out of the packages, and the Python and JS `SecondaryGraph` skip them when pointed at the repository's `derived/` directory; pass an empty list to load them anyway. The Kotlin `SecondaryGraph` takes the spaces its caller loads, so the caller decides.

Vectors are on by default in the CLIs and the skill (cosine term in novelty); library callers on the JVM and in Python pass them explicitly; the SWOW-derived word vectors in `swow/` are on by default too and take precedence for pairs whose concepts both have a cue word, `--no-word-vectors` disables them; `--no-vectors` disables them and caller-supplied `embeddings` override them per concept. Provenance, from `data/vectors/vectors.json`: MiniLM-L6-v2 exported by the caller, **not the pinned upstream weights** (`pinnedWeights: false`); text encoded is the concept id with underscores as spaces. About 0.8 MB raw, 0.3 MB gzipped, per distribution.

`otherwise-data` is `@hereliesaz/otherwise-data` on npm and `otherwise-engine-data` on PyPI; SWOW lives in the same package (0.2.1 folded the separate `-swow` packages in; 0.2.0 was never published). The package license is mixed: its `swow/` files are CC BY-NC-ND 3.0 and the rest keep the terms in the table above, with every license text and NOTICE.md inside the package. Every distribution carries it: `@hereliesaz/otherwise` and `otherwise-engine` hard-depend on the data packages, `com.hereliesaz:otherwise` depends on the JVM data artifact `com.hereliesaz:otherwise-data` (JS and Wasm consumers use the npm packages), and the skill and `.azp` bundle the files. A fresh install therefore runs the SWOW and idiom paths, and the installed bundle is non-commercial. `scripts/verify-fresh-install.sh` proves it for npm and Python; `BundledDataTest` for the JVM.

## Licensing decisions on record

- **2026-12-05, Az (project owner): include SWOW and IdiomKB in the published packages and keep every Creative Commons attribution and license term.** The redistribution call is theirs, as it is in Infinite Prompts.
- **SWOW-EN18** is CC BY-NC-ND 3.0: non-commercial, no adaptations without permission, not to be passed on without the authors' permission. `swow/edges.tsv` is a pruned adaptation. **Az's stated position (2026-12-05): the graph the engine ships is derived from the SWOW data and is not a redistribution of it.** The licensing call is theirs. It also rests on the owner's stated permission to reuse the data for research; no separate permission from the authors for public redistribution has been obtained. This repository and its packages are public, and attribution to the authors is kept. If this position does not hold, remove `data/swow/` and unpublish the data packages that carry it; remoteness then reports unknown.
- **IdiomKB** states no license; the owner chose to ship it. Remove `data/idioms/` if the authors object.
- **wordfreq** frequencies are CC BY-SA 4.0: `norms.tsv` stays CC BY-SA 4.0 with attribution.
- **VerbNet**: its license for the 3.4 release is not confirmed here. Confirm before relying on `lexicon.tsv` outside the owner's own use.

## Using the engine without SWOW

The engine's own code never reads the bundled data: nothing in `kotlin/src/commonMain` or `jsMain` references `otherwise-data` (`EngineNeedsNoBundledDataTest` fails if it ever does). Word-association remoteness and SWOW word vectors are inputs the caller injects, so an app that cannot ship SWOW (non-commercial) excludes the data artifact and keeps the engine:

~~~kotlin
dependencies {
    implementation("com.hereliesaz:otherwise:<version>") {
        exclude(group = "com.hereliesaz", module = "otherwise-data")
    }
}
~~~

Checked on 2026-12-15 with `gradle dependencies --configuration runtimeClasspath` in an empty consumer: without the `exclude` the graph lists `otherwise-jvm` and `otherwise-data`; with it, `otherwise-jvm` only. JS and Wasm consumers never receive the data (they install the npm data packages separately).

What such an app still gets, all with no bundled file:

- ranking by structure: typed mechanisms (`linkMechanism`), observed use (`addEdge`), domains and communities, `BisociativeGraph.rankCandidates` and `findStructuralGaps`;
- semantic distance from the caller's own embeddings (`ConceptNode.embedding`, one encoder and dimension); without them distance is unknown and adds nothing, never zero;
- all four prompt modes, pair records, the untrusted-text option and `PromptContext` fed with whatever definition, lexicon, norm and idiom texts the caller owns;
- `MechanismSuggester` with the caller's own word lists, and `SecondaryGraph`; on the JVM, `BundledEvidence.load()` returns it over the research evidence bundled in the data artifact (elsewhere the caller loads the spaces).

What it does not get: SWOW word vectors (`ConceptNode.wordVector`, `WordVectors`), SWOW remoteness (`setAssociativeCost`, `remotenessWeight` has nothing to scale and adds 0, exactly as if the weight were 0), and the bundled library, definitions, lexicon, norms and idioms. Excluding the artifact drops all of them together. The other files carry their own terms (see the table): the project's own files are MIT, the lexicon and norms need attribution (norms stay CC BY-SA), IdiomKB states no license and VerbNet is unconfirmed. An app that wants some of them ships them itself with the notices intact.

Open for Az: a JVM artifact split (for example MIT-only core data in one artifact and SWOW in another) would make the exclusion unnecessary. It changes what `com.hereliesaz:otherwise` depends on, which the 2026-12-05 decision above covers, so it is not done here.

## Image premises

The engine has four modes: problem solving, rhetorical reframing, creative writing and `IMAGE_PREMISE`. An image premise prompt carries the mechanism meanings (`core/definitions.tsv`) and nothing else from these datasets: no lexicon words, no idioms. Its instruction forbids requiring either domain's objects, imagery or vocabulary, so word lists and idioms would contradict it. SWOW remoteness still applies, as a ranking signal only. The engine carries no image-generation prompt for any particular generator and none of the Infinite Prompts app's own concept catalog (`app-concepts.tsv`); those stay in Infinite Prompts.

## Regenerating

`scripts/build_lexicon.py`, `scripts/build_idioms.py` and `scripts/build_norms.py` rebuild `lexicon.tsv`, `idioms.tsv` and `norms.tsv` from their sources (they need those sources and, for idioms, an embedding model, so they are build-time only). `scripts/build_word_vectors.py` rebuilds `swow/word-vectors.tsv` from `swow/edges.tsv` (numpy and scipy, deterministic; `--check` compares with the shipped table) and `scripts/compare_word_vectors.py` reproduces the comparison in [WORD-VECTORS.md](WORD-VECTORS.md). `scripts/build_data_packages.py` assembles the two data packages (npm and PyPI) in `dist/`.

## Catalog rules

- Concept ids in `library.tsv` are frozen once released; stored histories refer to them.
- Library ids use underscores; the encoder reads them as words.
