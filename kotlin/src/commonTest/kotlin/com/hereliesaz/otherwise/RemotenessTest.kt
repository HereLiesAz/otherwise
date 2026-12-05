package com.hereliesaz.otherwise

import kotlin.test.*

class RemotenessTest {
    private val costs = (0..10).associate { "v$it" to it.toDouble() }

    private fun graph(withCosts: Boolean = true): BisociativeGraph = BisociativeGraph().apply {
        addNode(ConceptNode("t", NodeRole.PROBLEM_TENSION, "human"))
        for (v in costs.keys + "unknown") addNode(ConceptNode(v, NodeRole.DOMAIN_VEHICLE, "physics"))
        addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        for (id in costs.keys + listOf("t", "unknown")) linkMechanism(id, "m")
        if (withCosts) for ((v, c) in costs) setAssociativeCost("t", v, c)
    }

    @Test fun weightZeroLeavesScoresExactlyAsBefore() {
        val plain = graph(withCosts = false).findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 20)
        val withCosts = graph().findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 20)
        assertEquals(plain.associateBy { it.nodeB.id }.mapValues { it.value.noveltyScore }, withCosts.associateBy { it.nodeB.id }.mapValues { it.value.noveltyScore })
        assertEquals(costs.values.sorted(), withCosts.mapNotNull { it.associativeCost }.sorted())
    }

    @Test fun positiveWeightFavorsRemotePairsAndNeverInventsMissingCosts() {
        val base = graph(withCosts = false).findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 20).associateBy { it.nodeB.id }
        val gaps = graph().findStructuralGaps("t", NodeRole.DOMAIN_VEHICLE, 20, remotenessWeight = 0.25).associateBy { it.nodeB.id }
        assertEquals(base.getValue("unknown").noveltyScore, gaps.getValue("unknown").noveltyScore)
        assertNull(gaps.getValue("unknown").associativeCost)
        assertTrue(gaps.getValue("v9").noveltyScore > gaps.getValue("v5").noveltyScore)
        assertTrue(gaps.getValue("v5").noveltyScore > gaps.getValue("v1").noveltyScore)
        val bonus = { id: String -> gaps.getValue(id).noveltyScore - base.getValue(id).noveltyScore }
        assertEquals(0.0, bonus("v0"), 1e-12)
        assertEquals(0.125, bonus("v5"), 1e-12)
        assertEquals(0.25, bonus("v10"), 1e-12)
    }

    @Test fun rejectsCostsForUnknownConceptsOrNonFiniteValues() {
        val g = graph()
        assertFailsWith<IllegalArgumentException> { g.setAssociativeCost("t", "nope", 1.0) }
        assertFailsWith<IllegalArgumentException> { g.setAssociativeCost("t", "far", Double.NaN) }
    }
}
