package com.hereliesaz.otherwise

/**
 * Rank every tension-to-vehicle pair of a concept catalog. One implementation for every client: the browser
 * runtime (`rankAssociations` in BrowserApi) and the JVM clients call this.
 *
 * Rows contain id, role, domain, and pipe-separated mechanism IDs. Observations contain two tab-separated concept
 * IDs per successful use. Embedding rows contain id and comma-separated genuine vectors from a single encoder.
 * Remoteness rows are `anchor<TAB>remote<TAB>cost` from [AssociationIndex.costs]; the weight (default 0) scales
 * them into novelty. Results are `anchor, remote, novelty, observed count, shared mechanisms, optional cosine
 * distance, optional association cost`, tab-separated, best first (by novelty, then ids).
 * Word-vector rows are `id<TAB>v1,v2,...` from [wordVectorRows]; a pair that has them on both sides uses their cosine
 * distance, any other pair falls back to the embeddings. The CLIs pass them by default.
 */
fun rankAssociationRows(
    rows: List<String>,
    observations: List<String>,
    embeddings: List<String> = emptyList(),
    remoteness: List<String> = emptyList(),
    remotenessWeight: Double = 0.0,
    wordVectors: List<String> = emptyList(),
): List<String> {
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
        .map { listOf(it.nodeA.id, it.nodeB.id, it.noveltyScore.toString(), it.observedCooccurrence.toString(), it.sharedBridges.joinToString("|"), it.semanticDistance?.toString().orEmpty(), it.associativeCost?.toString().orEmpty()).joinToString("\t") }
}
