@file:OptIn(kotlin.js.ExperimentalJsExport::class)

import com.hereliesaz.otherwise.*

/** Narrow JS boundary: rows contain id, role, domain, and pipe-separated mechanism IDs.
 * Observations contain two tab-separated concept IDs per successful use.
 * Embedding rows contain id and comma-separated genuine vectors from a single encoder.
 * Remoteness rows are `anchor<TAB>remote<TAB>cost` from [AssociationIndex.costs]; the weight (default 0) scales them into novelty.
 * Word-vector rows are `id<TAB>v1,v2,...` from [WordVectorIndex.rows]; a pair that has them on both sides uses their cosine distance, any other pair falls back to the embeddings.
 * Results contain anchor, remote concept, novelty, observed count, shared mechanisms, optional cosine distance and optional association cost.
 */
@JsExport
fun rankAssociations(rows: Array<String>, observations: Array<String>, embeddings: Array<String> = emptyArray(), remoteness: Array<String> = emptyArray(), remotenessWeight: Double = 0.0, wordVectors: Array<String> = emptyArray()): Array<String> {
    val graph = BisociativeGraph()
    val parsed = rows.map { it.split('\t').also { fields -> require(fields.size == 4) } }
    val vectors = mutableMapOf<String, List<Double>>()
    val known = parsed.map { it[0] }.toSet()
    var dimension: Int? = null
    for (row in embeddings) {
        val fields = row.split('\t'); require(fields.size == 2 && fields[0] in known && fields[0] !in vectors)
        val values = fields[1].split(',').map { it.toDouble() }
        require(values.isNotEmpty() && values.all { it.isFinite() } && values.any { it != 0.0 })
        if (dimension == null) dimension = values.size
        require(values.size == dimension)
        vectors[fields[0]] = values
    }
    val wordVecs = mutableMapOf<String, List<Double>>()
    var wordDimension: Int? = null
    for (row in wordVectors) {
        val fields = row.split('\t'); require(fields.size == 2 && fields[0] in known && fields[0] !in wordVecs)
        val values = fields[1].split(',').map { it.toDouble() }
        require(values.isNotEmpty() && values.all { it.isFinite() } && values.any { it != 0.0 })
        if (wordDimension == null) wordDimension = values.size
        require(values.size == wordDimension)
        wordVecs[fields[0]] = values
    }
    for (fields in parsed) graph.addNode(ConceptNode(fields[0], NodeRole.valueOf(fields[1]), fields[2].ifEmpty { null }, vectors[fields[0]], wordVecs[fields[0]]))
    for (fields in parsed) for (bridge in fields[3].split('|').filter { it.isNotEmpty() }) graph.linkMechanism(fields[0], bridge)
    val ids = graph.concepts().map { it.id }.toSet()
    for (observation in observations) {
        val pair = observation.split('\t')
        if (pair.size == 2 && pair[0] in ids && pair[1] in ids) graph.addEdge(pair[0], pair[1])
    }
    for (entry in remoteness) {
        val f = entry.split('\t')
        require(f.size == 3 && f[0] in ids && f[1] in ids)
        graph.setAssociativeCost(f[0], f[1], f[2].toDouble())
    }
    return graph.concepts().filter { it.role == NodeRole.PROBLEM_TENSION }.flatMap { anchor ->
        graph.findStructuralGaps(anchor.id, NodeRole.DOMAIN_VEHICLE, rows.size, Double.POSITIVE_INFINITY, remotenessWeight = remotenessWeight)
    }.sortedWith(compareByDescending<StructuralGap> { it.noveltyScore }.thenBy { it.nodeA.id }.thenBy { it.nodeB.id })
        .map { listOf(it.nodeA.id, it.nodeB.id, it.noveltyScore.toString(), it.observedCooccurrence.toString(), it.sharedBridges.joinToString("|"), it.semanticDistance?.toString().orEmpty(), it.associativeCost?.toString().orEmpty()).joinToString("\t") }.toTypedArray()
}

/** The IMAGE_PREMISE instruction, for callers that build the rest of the prompt themselves. */
@JsExport
fun imageSynthesisInstruction(): String = synthesisInstruction(SynthesisMode.IMAGE_PREMISE)

/** Mode names are SynthesisMode constants (e.g. PROBLEM_SOLVING); unknown names throw. */
@JsExport
fun synthesisInstructionFor(mode: String, rhetoricalDevice: String = "chiasmus"): String =
    synthesisInstruction(SynthesisMode.valueOf(mode), rhetoricalDevice)

/** Same prompt as the Kotlin synthesisPrompt for a ranked pair; bridges are pipe-separated mechanism IDs. */
@JsExport
fun synthesisPromptFor(anchor: String, remote: String, bridges: String, mode: String, rhetoricalDevice: String = "chiasmus"): String =
    synthesisPrompt(
        StructuralGap(ConceptNode(anchor), ConceptNode(remote), 0.0, 0.0, bridges.split('|').filter { it.isNotEmpty() }, null, true),
        SynthesisMode.valueOf(mode), rhetoricalDevice)

/** Reference blocks (mechanism meanings; lexical material and idioms outside IMAGE_PREMISE) for pipe-separated bridges.
 * Arguments are raw TSV texts; pass an empty string for any that is not needed.
 */
@JsExport
fun synthesisContextFor(mode: String, bridges: String, definitions: String = "", lexicon: String = "", norms: String = "", idioms: String = ""): String =
    PromptContext(definitions, lexicon, norms, idioms).blocks(bridges.split('|').filter { it.isNotEmpty() }, SynthesisMode.valueOf(mode))

/** synthesisPromptFor followed by the context blocks, exactly as the Kotlin synthesisPrompt builds it. */
@JsExport
fun synthesisPromptWithContext(anchor: String, remote: String, bridges: String, mode: String, rhetoricalDevice: String = "chiasmus", definitions: String = "", lexicon: String = "", norms: String = "", idioms: String = "", idiomMinCosine: Double = 0.4): String =
    synthesisPrompt(
        StructuralGap(ConceptNode(anchor), ConceptNode(remote), 0.0, 0.0, bridges.split('|').filter { it.isNotEmpty() }, null, true),
        SynthesisMode.valueOf(mode), rhetoricalDevice, PromptContext(definitions, lexicon, norms, idioms, idiomMinCosine))

/** Parse and validate concept row text; throws with the offending line named. */
@JsExport
fun parseConceptRows(text: String): Array<String> = ConceptRows.parse(text).toTypedArray()

/** A parsed word-association graph. Build once from the edges text, then query. */
@JsExport
class AssociationIndex(edges: String) {
    private val graph = AssociationGraph.parse(edges)
    val words: Int get() = graph.size

    /** `anchor<TAB>remote<TAB>cost` for every tension x vehicle with cue words (id<TAB>word text) and a path. */
    fun costs(words: String, rows: Array<String>): Array<String> = associationCosts(graph, words, rows.toList()).toTypedArray()

    /** `hops<TAB>cost<TAB>w1 > w2 > ...`, or an empty string when there is no path in the stored edges. */
    fun path(a: String, b: String): String = graph.path(a, b)?.let { "${it.hops}\t${it.cost}\t${it.chain.joinToString(" > ")}" }.orEmpty()

    /** `word<TAB>strength` lines, strongest first. */
    fun near(word: String, count: Int = 15): Array<String> = graph.near(word, count).map { "${it.first}\t${it.second}" }.toTypedArray()

    /** Cosine of response vectors, or NaN when either word is not a cue. */
    fun cosine(a: String, b: String): Double = graph.responseCosine(a, b) ?: Double.NaN
}

/** SWOW-derived word vectors. Build once from `swow/word-vectors.tsv`, then query. */
@JsExport
class WordVectorIndex(table: String) {
    private val vectors = WordVectors.parse(table)
    val words: Int get() = vectors.size
    val dimension: Int get() = vectors.dimension

    /** `id<TAB>v1,v2,...` for every concept whose cue word (id<TAB>word text) is in the table; feed to rankAssociations as wordVectors. */
    fun rows(words: String, rows: Array<String>): Array<String> = wordVectorRows(vectors, words, rows.toList()).toTypedArray()

    /** Cosine similarity of two words, or NaN when either is not in the table. */
    fun cosine(a: String, b: String): Double = vectors.cosine(a, b) ?: Double.NaN
}

/** Replay a task-local intent graph. See docs/INTENT-DISCOVERY.md for the row contract. */
@JsExport
fun intentPlan(axes: Array<String>, options: Array<String>, comparisons: Array<String>, events: Array<String>): Array<String> =
    Intent.plan(axes.toList(), options.toList(), comparisons.toList(), events.toList()).toTypedArray()

/** Executable linking root; exported functions are called by JS consumers, not main. */
fun main() = Unit
