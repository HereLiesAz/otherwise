package com.hereliesaz.otherwise

import kotlin.test.*

class WordVectorsTest {
    private val table = "# header\na\t3,4\nb\t3,4\nc\t-4,3\n"

    @Test fun parseCosineAndUnknowns() {
        val wv = WordVectors.parse(table)
        assertEquals(3, wv.size); assertEquals(2, wv.dimension)
        assertEquals(1.0, wv.cosine("a", "B")!!, 1e-12)
        assertEquals(0.0, wv.cosine("a", "c")!!, 1e-12)
        assertNull(wv.cosine("a", "missing"))
        assertTrue("A" in wv)
    }

    @Test fun rejectsMalformedTables() {
        for (bad in listOf("", "# only a comment\n", "a\t0,0\n", "a\t1,2\nb\t1,2,3\n", "a\t1.5,2\n", "a b\n"))
            assertFails(bad) { WordVectors.parse(bad) }
    }

    private fun graph(wordVectors: Boolean) = BisociativeGraph().apply {
        addNode(ConceptNode("t", NodeRole.PROBLEM_TENSION, "human", listOf(1.0, 0.0), if (wordVectors) listOf(1.0, 0.0, 0.0) else null))
        addNode(ConceptNode("both", NodeRole.DOMAIN_VEHICLE, "physics", listOf(1.0, 0.0), if (wordVectors) listOf(0.0, 1.0, 0.0) else null))
        addNode(ConceptNode("embed_only", NodeRole.DOMAIN_VEHICLE, "physics", listOf(0.0, 1.0)))
        addNode(ConceptNode("bare", NodeRole.DOMAIN_VEHICLE, "physics"))
        addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        for (id in listOf("t", "both", "embed_only", "bare")) linkMechanism(id, "m")
    }

    @Test fun wordVectorsDecideAPairThatHasThemOnBothSidesAndEmbeddingsDecideTheRest() {
        val gaps = graph(true).findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 10).associateBy { it.nodeB.id }
        assertEquals(1.0, gaps.getValue("both").semanticDistance!!, 1e-12)
        assertEquals(1.0, gaps.getValue("embed_only").semanticDistance!!, 1e-12)
        assertNull(gaps.getValue("bare").semanticDistance)
    }

    @Test fun withoutWordVectorsTheEmbeddingDistanceIsUsedUnchanged() {
        val gaps = graph(false).findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 10).associateBy { it.nodeB.id }
        assertEquals(0.0, gaps.getValue("both").semanticDistance!!, 1e-12)
    }

    @Test fun rowsSkipBridgesAndConceptsWithoutAVector() {
        val rows = listOf("t\tPROBLEM_TENSION\thuman\tm", "v\tDOMAIN_VEHICLE\tphysics\tm", "w\tDOMAIN_VEHICLE\tphysics\tm", "m\tMECHANISM_BRIDGE\t\t")
        val out = wordVectorRows(WordVectors.parse(table), "t\ta\nv\tc\nw\tnope\nm\ta", rows)
        assertEquals(listOf("t\t3,4", "v\t-4,3"), out)
    }

    @Test fun remotenessResidualOnlyAppliesToPairsScoredByWordVectors() {
        val g = BisociativeGraph()
        g.addNode(ConceptNode("t", NodeRole.PROBLEM_TENSION, "h", null, listOf(1.0, 0.0)))
        for (i in 0..10) {
            g.addNode(ConceptNode("s$i", NodeRole.DOMAIN_VEHICLE, "p", null, listOf(1.0 - i / 10.0, i / 10.0)))
            g.addNode(ConceptNode("e$i", NodeRole.DOMAIN_VEHICLE, "p"))
        }
        g.addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        for (n in g.concepts()) if (n.role != NodeRole.MECHANISM_BRIDGE) g.linkMechanism(n.id, "m")
        for (i in 0..10) { g.setAssociativeCost("t", "s$i", i.toDouble()); g.setAssociativeCost("t", "e$i", i.toDouble()) }
        val base = g.findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 50).associate { it.nodeB.id to it.noveltyScore }
        val with = g.findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 50, remotenessWeight = 0.25).associate { it.nodeB.id to it.noveltyScore }
        val bonus = { id: String -> with.getValue(id) - base.getValue(id) }
        assertEquals(0.25, bonus("e10"), 1e-12)
        assertEquals(0.0, bonus("s10"), 1e-12)
        for (i in 0..10) assertTrue(bonus("s$i") <= bonus("e$i") + 1e-12)
    }
}
