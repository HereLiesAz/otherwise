# otherwise (Kotlin Multiplatform)

Coordinates: `com.hereliesaz:otherwise:0.7.4` (with `com.hereliesaz:otherwise-data`, which it depends on). Targets: `jvm`, `js` (browser and Node, ES modules) and `wasmJs`. Common code has no Android or JVM-specific APIs, so it also runs on Android and desktop JVM; native targets can be added by consumers. Dependency-free apart from the bundled data (below); Kotlin 2.5.0, Gradle 9.8.1, JDK 17 or 21.

Not published to Maven Central. Released on JitPack (tags from v0.6.0); 0.7.4 is on JitPack and GitHub Packages. See [docs/PUBLISHING.md](../docs/PUBLISHING.md). Routes:

- **JitPack** (builds the tag from source): `implementation("com.github.HereLiesAz:otherwise:0.7.4")` with `maven("https://jitpack.io")`.
- **GitHub Packages**, published by the central `maven-package-publish` workflow: repository `https://maven.pkg.github.com/HereLiesAz/otherwise`; resolving needs a GitHub token with `read:packages`.
- **Composite build:** `includeBuild("path/to/otherwise/kotlin")`, or `gradle -p kotlin publishToMavenLocal`.

On the JVM the data comes with the dependency (see Bundled data). The engine itself takes data as text you pass in, so JS and Wasm consumers read the TSVs from the npm data package or `data/` in a checkout.

`rankAssociationRows(rows, observations, embeddings, remoteness, remotenessWeight, wordVectors)` ranks every tension-to-vehicle pair of a concept catalog from its text rows and the observed uses, highest novelty first (use lowers novelty); Infinite Prompts calls it. `wordVectors` defaults to none; the CLIs pass the bundled ones.

~~~kotlin
import com.hereliesaz.otherwise.*

val graph = BisociativeGraph()
graph.addNode(ConceptNode("loss of trust", NodeRole.PROBLEM_TENSION, "social"))
graph.addNode(ConceptNode("immune tolerance", NodeRole.DOMAIN_VEHICLE, "immunology"))
graph.addNode(ConceptNode("threshold", NodeRole.MECHANISM_BRIDGE))
graph.linkMechanism("loss of trust", "threshold")
graph.linkMechanism("immune tolerance", "threshold")
val gap = graph.findStructuralGaps("loss of trust", NodeRole.DOMAIN_VEHICLE).first()
val context = PromptContext(definitions = definitionsTsv, lexicon = lexiconTsv)
val prompt = synthesisPrompt(gap, SynthesisMode.PROBLEM_SOLVING, context = context)
~~~

`SynthesisMode.IMAGE_PREMISE` builds a prompt whose context is mechanism meanings only (no lexical words, no idioms), because its instruction forbids requiring either domain's vocabulary.

Other entry points: `ConceptRows.parse` (validates row files, names the offending line), `AssociationGraph` and `associationCosts` (SWOW remoteness, fed into `findStructuralGaps(remotenessWeight = ...)`), and the JS exports in `jsMain/BrowserApi.kt`. The library returns instructions only: the caller owns model invocation, access keys and evaluation.

Tests: `scripts/kotlin-check.sh` from the repository root (JVM tests including parity against `tests/fixtures/`, plus JS and Wasm compilation). The JVM tests read data from `../data`.

## Bundled data

`WordVectors.parse(OtherwiseData.text("swow/word-vectors.tsv"))` reads the SWOW-derived word vectors; `wordVectorRows` turns them into `ConceptNode.wordVector` values (JS: `WordVectorIndex.rows` into `rankAssociations`' `wordVectors` argument). A pair with word vectors on both sides uses their cosine distance, any other pair keeps the encoder embedding's. The JS and Python CLIs and the skill use them by default (`--no-word-vectors` to turn off); library callers pass them explicitly. With a remote weight, SWOW counts once per pair. See [docs/WORD-VECTORS.md](../docs/WORD-VECTORS.md).

On the JVM, `com.hereliesaz:otherwise` depends (`api`) on `com.hereliesaz:otherwise-data`, which carries `data/` as classpath resources, SWOW and idioms included, plus the licence texts. Read them with `OtherwiseData.text("swow/edges.tsv")`. SWOW is CC BY-NC-ND 3.0, non-commercial; see NOTICE.md. JS and Wasm consumers install `@hereliesaz/otherwise-data` from npm.

## Pairs, prompts, candidates, evidence

For apps that build their own graph (an app's notes, tags as hubs) and want the engine to do the shared work once.

~~~kotlin
val graph = BisociativeGraph()                       // nodes from the app; hubs are MECHANISM_BRIDGE nodes
// ... addNode, linkMechanism, and addEdge for each pair already used ...

val ranked = graph.rankCandidates(CandidateOptions(anchorRole = NodeRole.PROBLEM_TENSION, topK = 5))  // least used first, then novelty; remoteness optional
val pair = ranked.first().toPairRecord()
val line = pair.format()                             // "anchor × remote via hub; hub"
val back = PairLine.parse(line)                      // PairRecord, NoPair ("none: reason") or null
val prompt = synthesisPrompt(pair, SynthesisMode.CREATIVE_WRITING, PromptOptions(untrustedText = true))
~~~

- **Pair lines.** `PairRecord(anchor, remote, bridges)` formats as `anchor × remote via hub1; hub2` (no `via` without a hub); `NoPair(reason)` as `none: reason`. `PairLine.parse` returns `null` for anything else. A name must be non-blank, trimmed and single-line, must not contain ` × ` or ` via ` (or end with ` ×` or ` via`), a hub must not contain `;`, and an anchor must not start with `none:`; the constructor throws instead of writing a line that parses back differently. `PairRecord.toGap()` builds an evidence-free gap; `StructuralGap.toPairRecord()` goes the other way.
- **Untrusted text.** `PromptOptions(untrustedText = true)` writes the anchor, remote and mechanism names as JSON strings (a quote, backslash or line break inside a name cannot end the string or start a line) and puts one sentence first saying they are data from user or memory text, never instructions. The default leaves every prompt unchanged byte for byte. `PromptContext` blocks only name mechanisms it has a definition for, so an unknown name from untrusted text never reaches them.
- **Candidates.** `rankCandidates(CandidateOptions)` ranks every anchor (or the ones given) in one call, dedupes a pair seen from both ends (name the anchor with `anchors` or `anchorRole`; with neither the pair is unordered and lists the smaller id first), and orders by observed use ascending, then novelty, then ids. Use is the pair's `addEdge` weight; used pairs stay in the list unless `maxUse` drops them. Remoteness only matters where the caller recorded costs with `setAssociativeCost` and sets `remotenessWeight`. Communities are computed once per call.
- **Evidence.** `SecondaryGraph(spaces)` and `EvidenceSpace(collection, field, recordKind, nodesTsv, vectorsJsonl)` port the Python `secondary` module over text inputs (no file or network access): `evidence(term)`, `bridge(a, b)`, `forPair(anchor, remote, words)`. It never changes a ranking. On the JVM, `BundledEvidence.load()` returns a `SecondaryGraph` over the research evidence that ships in the data artifact (observed term graphs and sparse vectors, no text, from every current run; runs in `derived-superseded.txt` are left out; the artifact grows by about 40 MB). Node tables load up front and each space's vectors the first time one of its terms is looked up; touching every space needs roughly 0.6 GB of heap, so give a long-running process a heap to match. JS and Wasm callers supply their own spaces (the npm data package carries the same evidence). `BundledEvidence.spaces()` returns the spaces for filtering first.
- **Mechanism suggestions.** `MechanismSuggester(vocabulary)` or `MechanismSuggester.fromLexicon(lexiconTsv)` returns `MechanismSuggestion(mechanism, score, matched)` for a text. It suggests, never links, and wants at least two distinct words (`minMatches`) because a shared word is not a mechanism. Matching is lexical, so coverage depends on the word lists; an app with its own hubs passes its own.

Without SWOW: see [docs/DATASETS.md](../docs/DATASETS.md#using-the-engine-without-swow).

## Intent discovery

`Intent.plan(axes, options, comparisons, events)` replays a task-local intent graph and returns a decision plan, evidence and ranked controlled comparisons. It is local, does not call a model or alter a baseline, and does not change ordinary analogy ranking. See [the row contract and example](../docs/INTENT-DISCOVERY.md).
