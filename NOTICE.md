# Notice

This repository's **code** is MIT (see LICENSE). The **data** under `data/` is not covered by that license; each dataset keeps the terms below, and anyone receiving it is bound by them. Full license texts are in `LICENSES/` (SPDX text for CC BY 4.0, CC BY-SA 4.0 and CC BY-NC-ND 3.0).

| Data | Where | Terms |
| --- | --- | --- |
| `library.tsv`, `definitions.tsv`, `swow-words.tsv`, `concepts.md` | `data/core/` | The project's own authored data, MIT. |
| `lexicon.tsv` | `data/core/` | Derived from Open English WordNet 2024 (CC BY 4.0, with Princeton's WordNet 3.0 notice) and VerbNet 3.4 (license unconfirmed, see below). |
| `norms.tsv` | `data/norms/` | wordfreq, CC BY-SA 4.0. The file stays CC BY-SA 4.0. |
| `idioms.tsv` | `data/idioms/` | IdiomKB (no stated license) plus 12 MAGPIE idioms (CC BY 4.0). Redistributed on the project owner's decision, below. |
| `edges.tsv` | `data/swow/` | SWOW-EN18 (CC BY-NC-ND 3.0), pruned adaptation. Non-commercial. Shipped as a derived graph, on the project owner's position, below. |
| `word-vectors.tsv`, `word-vectors.json` | `data/swow/` | PPMI + SVD word vectors computed from `edges.tsv` (derived data; terms and position as for `edges.tsv`, below). Non-commercial. |
| `evidence/` | built from `research/corpora/derived` | Observed term graphs and sparse context vectors computed from the research corpora (titles, abstracts and crawled pages). No source text is kept. Included on the project owner's decision, 2026-12-07; see `research/corpora/SOURCES.md` for the sources. |
| `vectors.tsv`, `vectors.json` | `data/vectors/` | all-MiniLM-L6-v2 embeddings of concept ids (model: Apache-2.0). `vectors.json` records how they were produced. |

## Sources

- **Open English WordNet 2024 edition** (en-word.net; McCrae, J. P., Rademaker, A., Bond, F., Rudnicka, E., & Fellbaum, C. (2019). English WordNet 2019: an open-source WordNet for English. GWC 2019). CC BY 4.0, carrying forward Princeton's notice: "WordNet Copyright 2006 by Princeton University. All rights reserved." Used: synonyms and direct hyponyms of hand-chosen synsets.
- **VerbNet 3.4**, University of Colorado Boulder (github.com/cu-clear/verbnet). Hand-picked verb classes and their members. Cite Kipper-Schuler (2006). The license of the VerbNet release has not been confirmed by this project; check it before redistributing `lexicon.tsv` outside your own use.
- **Small World of Words, SWOW-EN18** (De Deyne, S., Navarro, D. J., Perfors, A., Brysbaert, M., & Storms, G. (2019). The "Small World of Words" English word association norms for over 12,000 cue words. Behavior Research Methods, 51, 987-1006. https://doi.org/10.3758/s13428-018-1115-7). Licensed CC BY-NC-ND 3.0: **non-commercial use only; no adaptations without permission.** `data/swow/edges.tsv` is an adaptation: the 20 strongest R123 responses per cue (244,242 edges, 24,907 words) with R1 strengths. Attribution to the authors above is required wherever it is used. Do not use it commercially. `data/swow/word-vectors.tsv` is computed from that graph (128-dimension PPMI + SVD vectors, one per word, quantized to integers; method in `word-vectors.json` and `docs/WORD-VECTORS.md`). It holds no association strengths or responses, only a low-dimensional embedding of them, and carries the same attribution and the same non-commercial terms.
- **wordfreq** (Speer, R. 2022, Zenodo 10.5281/zenodo.7199437; code Apache-2.0, data CC BY-SA 4.0, drawn from Wikipedia, subtitles, news, books, web text and social media). `norms.tsv` holds Zipf frequencies (log10 occurrences per billion words) for 38,382 words. It is a frequency proxy for familiarity, not concreteness. Regenerate with `scripts/build_norms.py`.
- **IdiomKB** (Wang, S. et al., 2024, "Translate Meanings, Not Just Words: IdiomKB's Role in Optimizing Idiomatic Translation with Language Models", AAAI 2024; github.com/lishuang-w/IdiomKB), found through the Idioms Research inventory (Flor, Liu & Feldman 2025, github.com/maafiah/IdiomsResearch). The repository states no license. Meanings are model-written, not from a dictionary. The bridge columns are cosines from `sentence-transformers/all-MiniLM-L6-v2` between each idiom and each mechanism definition; they are noisy. 12 idioms come from **MAGPIE** (Haagsma, H., Bos, J. & Nissim, M. 2020, LREC; github.com/hslh/magpie-corpus, CC BY 4.0) and have no meaning text. Regenerate with `scripts/build_idioms.py`.
- **all-MiniLM-L6-v2** (sentence-transformers; Apache-2.0) produced `vectors.tsv`. Those vectors come from an ONNX export of the checkpoint, not the upstream pinned file (see `vectors.json`).

Not bundled and not used: COCA and other english-corpora.org data (licensed) and the English Lexicon Project.

## Redistribution decisions of record

On 2026-12-05 the project owner (Az) decided that SWOW and IdiomKB are included in the published `otherwise` packages, with every Creative Commons attribution and license term kept intact, and that the redistribution call is theirs, as it is in Infinite Prompts. The owner's position on SWOW is that the graph this project ships (`data/swow/edges.tsv`) is derived from the SWOW data and is not a redistribution of it. The licensing call is the owner's. The owner's earlier stated basis, permission to reuse the data for research, stands alongside it; this project has not obtained separate permission from the authors for public redistribution. Attribution to the authors is kept wherever the graph is used. Consequences:

- SWOW, and the word vectors derived from it, ship in every distribution: the skill bundle, the `.azp`, the JVM artifact (`com.hereliesaz:otherwise-data`, a dependency of `com.hereliesaz:otherwise`), and the npm and PyPI data packages (`@hereliesaz/otherwise-data`, `otherwise-engine-data`), which the main packages hard-depend on. Each carries a copy of this notice and the CC BY, CC BY-SA and CC BY-NC-ND 3.0 texts; the package license is mixed, and the `swow/` files are the non-commercial ones. The engine code stays MIT, but anyone installing a distribution receives SWOW and is bound by its non-commercial terms. JS and Wasm Kotlin consumers get the data from the npm packages.
- IdiomKB ships inside the data package with its status stated here. If its authors object, delete `data/idioms/` and the engine degrades to no idiom block.
- If this position does not hold, delete `data/swow/` (the word vectors go with it); remoteness then reports unknown.

See `docs/DATASETS.md`.
