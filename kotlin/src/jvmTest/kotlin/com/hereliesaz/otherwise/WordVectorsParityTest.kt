package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The Kotlin reader and ranker must match the numpy cosines and the Python engine's ranking, recorded in tests/fixtures. */
class WordVectorsParityTest {
    private val vectors = WordVectors.parse(File("../data/swow/word-vectors.tsv").readText())
    private fun golden(name: String) = File("../tests/fixtures/$name").readLines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.split('\t') }

    @Test fun bundledTableHasTheDocumentedShape() {
        assertEquals(24_907, vectors.size)
        assertEquals(128, vectors.dimension)
    }

    @Test fun cosinesMatchNumpy() {
        val g = golden("word-vectors-golden.tsv")
        assertTrue(g.size >= 35)
        for ((a, b, c) in g) assertEquals(c.toDouble(), vectors.cosine(a, b)!!, 1e-9, "$a $b")
    }

    @Test fun rankingWithWordVectorsMatchesThePythonGolden() {
        val g = golden("word-vectors-ranking-golden.tsv")
        val anchors = g.map { it[0] }.distinct()
        val library = File("../data/core/library.tsv").readLines().filter { it.isNotBlank() && !it.startsWith("#") }
        val rows = library.filter { val f = it.split('\t'); f[1] != "PROBLEM_TENSION" || f[0] in anchors }
        val vecs = wordVectorRows(vectors, File("../data/core/swow-words.tsv").readText(), rows).associate { it.split('\t').let { f -> f[0] to f[1].split(',').map(String::toDouble) } }
        val graph = BisociativeGraph()
        val parsed = rows.map { it.split('\t') }
        for (f in parsed) graph.addNode(ConceptNode(f[0], NodeRole.valueOf(f[1]), f[2].ifEmpty { null }, null, vecs[f[0]]))
        for (f in parsed) for (b in f[3].split('|').filter { it.isNotEmpty() }) graph.linkMechanism(f[0], b)
        for (a in anchors) {
            val top = graph.findStructuralGaps(a, NodeRole.DOMAIN_VEHICLE, rows.size, Double.POSITIVE_INFINITY)
                .sortedWith(compareByDescending<StructuralGap> { it.noveltyScore }.thenBy { it.nodeB.id }).take(8)
            val want = g.filter { it[0] == a }
            assertEquals(want.map { it[1] }, top.map { it.nodeB.id }, a)
            for ((w, t) in want.zip(top)) {
                assertEquals(w[2].toDouble(), t.noveltyScore, 1e-9)
                assertEquals(w[3].toDouble(), t.semanticDistance!!, 1e-9)
            }
        }
    }

    @Test fun remotenessCountsSwowOnceAndMatchesThePythonGolden() {
        val g = golden("word-vectors-remote-golden.tsv")
        val anchors = g.map { it[0] }.distinct()
        val library = File("../data/core/library.tsv").readLines().filter { it.isNotBlank() && !it.startsWith("#") }
        val rows = library.filter { val f = it.split('\t'); f[1] != "PROBLEM_TENSION" || f[0] in anchors }
        val words = File("../data/core/swow-words.tsv").readText()
        val vecs = wordVectorRows(vectors, words, rows).associate { it.split('\t').let { f -> f[0] to f[1].split(',').map(String::toDouble) } }
        val costs = associationCosts(AssociationGraph.parse(File("../data/swow/edges.tsv").readText()), words, rows)
        val graph = BisociativeGraph()
        val parsed = rows.map { it.split('\t') }
        for (f in parsed) graph.addNode(ConceptNode(f[0], NodeRole.valueOf(f[1]), f[2].ifEmpty { null }, null, vecs[f[0]]))
        for (f in parsed) for (b in f[3].split('|').filter { it.isNotEmpty() }) graph.linkMechanism(f[0], b)
        for (c in costs) c.split('\t').let { graph.setAssociativeCost(it[0], it[1], it[2].toDouble()) }
        for (a in anchors) {
            val top = graph.findStructuralGaps(a, NodeRole.DOMAIN_VEHICLE, rows.size, Double.POSITIVE_INFINITY, remotenessWeight = 0.25)
                .sortedWith(compareByDescending<StructuralGap> { it.noveltyScore }.thenBy { it.nodeB.id }).take(8)
            val want = g.filter { it[0] == a }
            assertEquals(want.map { it[1] }, top.map { it.nodeB.id }, a)
            for ((w, t) in want.zip(top)) assertEquals(w[2].toDouble(), t.noveltyScore, 1e-9, "$a ${w[1]}")
        }
    }
}
