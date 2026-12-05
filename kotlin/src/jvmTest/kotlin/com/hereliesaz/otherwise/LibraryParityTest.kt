package com.hereliesaz.otherwise

import java.io.File
import kotlin.math.abs
import kotlin.test.*

/** The bundled library must rank exactly as the otherwise skill's compiled runtime did when the
 * golden file was recorded (tests/fixtures/library-golden.tsv: anchor, remote, novelty, observed, bridges).
 */
class LibraryParityTest {
    private val rows = ConceptRows.parse(File("../data/core/library.tsv").readText())

    private fun graph(): BisociativeGraph {
        val graph = BisociativeGraph()
        val parsed = rows.map { it.split('\t') }
        for (f in parsed) graph.addNode(ConceptNode(f[0], NodeRole.valueOf(f[1]), f[2].ifEmpty { null }))
        for (f in parsed) for (b in f[3].split('|').filter { it.isNotEmpty() }) graph.linkMechanism(f[0], b)
        return graph
    }

    @Test fun libraryHasTheDocumentedShape() {
        val counts = rows.groupingBy { it.split('\t')[1] }.eachCount()
        assertEquals(160, counts["MECHANISM_BRIDGE"])
        assertEquals(60, counts["PROBLEM_TENSION"])
        assertEquals(167, counts["DOMAIN_VEHICLE"])
    }

    @Test fun rankingMatchesTheSkillRuntimeGolden() {
        val golden = File("../tests/fixtures/library-golden.tsv").readLines().filter { it.isNotBlank() }.map { it.split('\t') }
        val graph = graph()
        val actual = golden.map { it[0] }.distinct().flatMap { anchor ->
            graph.findStructuralGaps(anchor, NodeRole.DOMAIN_VEHICLE, rows.size, Double.POSITIVE_INFINITY)
        }.sortedWith(compareByDescending<StructuralGap> { it.noveltyScore }.thenBy { it.nodeA.id }.thenBy { it.nodeB.id })
        assertEquals(golden.size, actual.size)
        golden.zip(actual).forEach { (g, a) ->
            assertEquals(g[0], a.nodeA.id); assertEquals(g[1], a.nodeB.id)
            assertTrue(abs(g[2].toDouble() - a.noveltyScore) < 1e-9, "novelty ${g[0]} ${g[1]}")
            assertEquals(g[4], a.sharedBridges.joinToString("|"))
        }
    }
}
