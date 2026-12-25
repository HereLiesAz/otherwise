package com.hereliesaz.otherwise

import kotlin.math.abs
import kotlin.math.ln
import kotlin.test.*

/** Regressions for audited defects. Expected values are worked by hand; mirrors python/tests/test_audit_regressions.py. */
class AuditRegressionsTest {
    private val rows = listOf("m\tMECHANISM_BRIDGE\t\t", "t\tPROBLEM_TENSION\ta\tm",
        "v1\tDOMAIN_VEHICLE\tb\tm", "v2\tDOMAIN_VEHICLE\tc\tm", "v3\tDOMAIN_VEHICLE\td\tm")
    // unused pair 1.0 + different domain 0.5 + one shared mechanism 0.1
    private val base = 1.6

    private fun assertNovelty(expected: Map<String, Double>, lines: List<String>) {
        val got = lines.associate { it.split('\t').let { f -> f[1] to f[2].toDouble() } }
        assertEquals(expected.keys, got.keys)
        for ((id, value) in expected) assertTrue(abs(value - got.getValue(id)) < 1e-9, "$id: ${got[id]} != $value")
    }

    private fun rank(costs: List<Int>, wordVectors: List<String> = emptyList()) = rankAssociationRows(
        rows.take(2 + costs.size), emptyList(), remoteness = costs.mapIndexed { i, c -> "t\tv${i + 1}\t$c" },
        remotenessWeight = 0.25, wordVectors = wordVectors)

    @Test fun strengthAboveOneIsIgnoredInsteadOfLooping() {
        val graph = AssociationGraph.parse("a\tb\t2\nb\tc\t1\nc\td\t0.5")
        assertNull(graph.path("a", "c"))
        assertTrue(abs(ln(2.0) - graph.path("b", "d")!!.cost) < 1e-12)
    }

    @Test fun twoCandidatesSpanTheScale() = assertNovelty(mapOf("v1" to base, "v2" to base + 0.25), rank(listOf(1, 9)))

    @Test fun threeCandidatesDoNotCollapseOntoTheMedian() =
        assertNovelty(mapOf("v1" to base, "v2" to base + 0.125, "v3" to base + 0.25), rank(listOf(1, 5, 9)))

    @Test fun swowIsNotCountedTwiceWithOneVectorScoredPair() =
        // cosine distance 1 adds 0.5; its SWOW cost may add nothing on top
        assertNovelty(mapOf("v1" to base + 0.5, "v2" to base), rank(listOf(9, 1), listOf("t\t1,0", "v1\t0,1")))

    @Test fun remotenessWeightMustBeFiniteAndNonnegative() {
        for (bad in listOf(-1.0, Double.NaN, Double.POSITIVE_INFINITY))
            assertFailsWith<IllegalArgumentException> { rankAssociationRows(rows, emptyList(), remotenessWeight = bad) }
    }

    @Test fun aConceptWithoutACueWordIsLookedUpById() {
        val graph = AssociationGraph.parse("wave\tforest\t0.5")
        val found = associationCosts(graph, "v1\tforest", listOf("wave\tPROBLEM_TENSION\ta\t", "v1\tDOMAIN_VEHICLE\tb\t"))
        assertEquals(listOf("wave", "v1"), found.single().split('\t').take(2))
    }

    @Test fun selfBridgeAndUndeclaredBridgeNameTheLine() {
        val self = assertFailsWith<IllegalArgumentException> { ConceptRows.parse("m\tMECHANISM_BRIDGE\t\tm") }
        assertTrue("line 1" in self.message!! && "references itself" in self.message!!)
        val missing = assertFailsWith<IllegalArgumentException> { ConceptRows.parse("m\tMECHANISM_BRIDGE\t\t\nt\tPROBLEM_TENSION\t\tnope") }
        assertTrue("line 2" in missing.message!!)
    }

    @Test fun inflectionsOfOneWordAreOneMatch() {
        val suggester = MechanismSuggester(mapOf("buffering" to listOf("buffer", "buffering", "reserve")))
        assertTrue(suggester.suggest("a buffer and more buffering").isEmpty())
        assertEquals("buffering", suggester.suggest("a buffer and a reserve").single().mechanism)
    }

    @Test fun integralIdiomThresholdPrintsTheSameOnEveryTarget() {
        val context = PromptContext(idioms = "break the ice\tto start talking\tm:1.0", idiomMinCosine = 1.0)
        assertTrue("cosine >= 1.0;" in context.blocks(listOf("m"), SynthesisMode.CREATIVE_WRITING))
    }

    @Test fun anIdiomTakesOneSlotWhateverItsCapitalisation() {
        val idioms = listOf("Break the ice\tx\tm:0.9", "break the ice\ty\tm:0.8", "a\t\tm:0.7", "b\t\tm:0.6", "c\t\tm:0.5")
        val text = PromptContext(idioms = idioms.joinToString("\n")).blocks(listOf("m"), SynthesisMode.CREATIVE_WRITING)
        assertTrue(text.endsWith("- m: \"Break the ice\" (x); \"a\"; \"b\"; \"c\""), text)
    }

    @Test fun unorderedCandidatePairsListTheSmallerIdFirst() {
        val graph = BisociativeGraph()
        for ((id, domain) in listOf("a" to "x", "b" to "y", "c" to "z")) graph.addNode(ConceptNode(id, NodeRole.DOMAIN_VEHICLE, domain))
        graph.addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        for (id in listOf("a", "b", "c")) graph.linkMechanism(id, "m")
        // the c->a direction costs more than a->c, so the better direction starts from the larger id
        graph.setAssociativeCost("a", "c", 1.0); graph.setAssociativeCost("c", "a", 9.0); graph.setAssociativeCost("c", "b", 1.0)
        val found = graph.rankCandidates(CandidateOptions(remotenessWeight = 0.25))
        assertTrue(found.isNotEmpty() && found.all { it.nodeA.id < it.nodeB.id })
    }

    @Test fun evidenceRoundsHalfUpAndSkipsNothingShared() {
        val graph = SecondaryGraph(listOf(EvidenceSpace("papers", "science--physics", "title",
            "term\tdocument_frequency\tbalanced_rate\nwave\t1\t0.5\necho\t1\t0.5\nrock\t1\t0.5",
            """{"term":"wave","context":{"pulse":0.0000025}}""" + "\n" + """{"term":"echo","context":{"pulse":1.0}}""" + "\n" + """{"term":"rock","context":{"stone":1.0}}""")))
        val found = graph.evidence("wave").getValue("science--physics").single()
        assertEquals(listOf("echo"), found.similar.map { it.term })
        assertEquals(floorSix(0.0000025), found.context.single().weight)
    }

    private fun floorSix(x: Double) = kotlin.math.floor(x * 1e6 + 0.5) / 1e6
}
