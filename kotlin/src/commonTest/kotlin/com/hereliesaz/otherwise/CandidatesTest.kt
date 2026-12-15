package com.hereliesaz.otherwise

import kotlin.test.*

class CandidatesTest {
    /** Two tensions, three vehicles in two domains, one shared mechanism, an unlinked vehicle and a same-domain vehicle. */
    private fun graph(): BisociativeGraph = BisociativeGraph().apply {
        addNode(ConceptNode("t1", NodeRole.PROBLEM_TENSION, "human"))
        addNode(ConceptNode("t2", NodeRole.PROBLEM_TENSION, "human"))
        addNode(ConceptNode("v1", NodeRole.DOMAIN_VEHICLE, "physics"))
        addNode(ConceptNode("v2", NodeRole.DOMAIN_VEHICLE, "biology"))
        addNode(ConceptNode("v3", NodeRole.DOMAIN_VEHICLE, "biology"))
        addNode(ConceptNode("unlinked", NodeRole.DOMAIN_VEHICLE, "biology"))
        addNode(ConceptNode("samedomain", NodeRole.DOMAIN_VEHICLE, "human"))
        addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        addNode(ConceptNode("m2", NodeRole.MECHANISM_BRIDGE))
        for (id in listOf("t1", "t2", "v1", "v2", "v3", "samedomain")) linkMechanism(id, "m")
        linkMechanism("t1", "m2"); linkMechanism("v3", "m2")
    }

    private fun ids(gaps: List<StructuralGap>) = gaps.map { it.nodeA.id to it.nodeB.id }

    @Test fun rankingASingleAnchorMatchesFindStructuralGapsAsASet() {
        val g = graph()
        val direct = g.findStructuralGaps("t1", NodeRole.DOMAIN_VEHICLE, 50, Double.POSITIVE_INFINITY)
        val ranked = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE, topK = 50))
        assertEquals(direct.associate { it.nodeB.id to it.noveltyScore }, ranked.associate { it.nodeB.id to it.noveltyScore })
        assertEquals(listOf("v1", "v2", "v3").toSet(), ranked.map { it.nodeB.id }.toSet())
    }

    @Test fun leastUsedPairsComeFirstAndUsedPairsAreKeptNotDropped() {
        val g = graph()
        g.addEdge("t1", "v3", 1.0)
        g.addEdge("t1", "v3", 1.0)
        g.addEdge("t1", "v2", 1.0)
        val ranked = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE, topK = 10))
        assertEquals(listOf("v1", "v2", "v3"), ranked.map { it.nodeB.id })
        assertEquals(listOf(0.0, 1.0, 2.0), ranked.map { it.observedCooccurrence })
    }

    @Test fun maxUseDropsPairsUsedMoreOften() {
        val g = graph()
        g.addEdge("t1", "v3", 2.0)
        g.addEdge("t1", "v2", 1.0)
        val fresh = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE, maxUse = 0.0))
        assertEquals(listOf("v1"), fresh.map { it.nodeB.id })
        val once = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE, maxUse = 1.0))
        assertEquals(listOf("v1", "v2"), once.map { it.nodeB.id })
    }

    @Test fun allAnchorsRankTogetherAndTopKCutsTheMergedList() {
        val g = graph()
        val all = g.rankCandidates(CandidateOptions(anchorRole = NodeRole.PROBLEM_TENSION, targetRole = NodeRole.DOMAIN_VEHICLE, topK = 100))
        assertEquals(setOf("t1", "t2"), all.map { it.nodeA.id }.toSet())
        assertEquals(6, all.size)
        val two = g.rankCandidates(CandidateOptions(anchorRole = NodeRole.PROBLEM_TENSION, targetRole = NodeRole.DOMAIN_VEHICLE, topK = 2))
        assertEquals(ids(all).take(2), ids(two))
        assertTrue(g.rankCandidates(CandidateOptions(topK = 0)).isEmpty())
    }

    @Test fun aPairReachableFromBothEndsAppearsOnce() {
        val g = graph()
        val pairs = g.rankCandidates(CandidateOptions(topK = 100)).map { setOf(it.nodeA.id, it.nodeB.id) }
        assertEquals(pairs.size, pairs.toSet().size)
        assertTrue(pairs.none { "m" in it || "m2" in it })
    }

    @Test fun withoutAnAnchorTheSmallerIdComesFirstAndAnAnchorRoleKeepsTheDirection() {
        val g = graph()
        val unordered = g.rankCandidates(CandidateOptions(topK = 100)).first { setOf(it.nodeA.id, it.nodeB.id) == setOf("t1", "v1") }
        assertEquals("t1" to "v1", unordered.nodeA.id to unordered.nodeB.id)  // t1 < v1
        val directed = g.rankCandidates(CandidateOptions(anchorRole = NodeRole.DOMAIN_VEHICLE, topK = 100)).first { setOf(it.nodeA.id, it.nodeB.id) == setOf("t1", "v1") }
        assertEquals("v1" to "t1", directed.nodeA.id to directed.nodeB.id)  // the vehicle is the anchor
    }

    @Test fun theOrderIsDeterministicAcrossCalls() {
        val g = graph()
        assertEquals(ids(g.rankCandidates(CandidateOptions(topK = 100))), ids(g.rankCandidates(CandidateOptions(topK = 100))))
    }

    @Test fun requireBridgeFalseAddsCommunityAndDistanceCandidates() {
        val g = graph()
        val strict = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), topK = 100)).map { it.nodeB.id }
        val loose = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), requireBridge = false, topK = 100)).map { it.nodeB.id }
        assertFalse("unlinked" in strict)
        assertTrue("unlinked" in loose)
    }

    @Test fun remotenessIsOptionalAndOnlyReordersPairsThatHaveACost() {
        val g = graph()
        val plain = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE))
        g.setAssociativeCost("t1", "v1", 0.5); g.setAssociativeCost("t1", "v2", 5.0); g.setAssociativeCost("t1", "v3", 9.0)
        val unweighted = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE))
        assertEquals(plain.map { it.noveltyScore }, unweighted.map { it.noveltyScore })
        val weighted = g.rankCandidates(CandidateOptions(anchors = listOf("t1"), targetRole = NodeRole.DOMAIN_VEHICLE, remotenessWeight = 1.0))
        assertEquals("v3", weighted.first().nodeB.id)
        assertTrue(weighted.first { it.nodeB.id == "v3" }.noveltyScore > unweighted.first { it.nodeB.id == "v3" }.noveltyScore)
    }

    @Test fun unknownAnchorsAndEmptyGraphsGiveNothingInsteadOfFailing() {
        assertTrue(BisociativeGraph().rankCandidates().isEmpty())
        assertTrue(graph().rankCandidates(CandidateOptions(anchors = listOf("nope"))).isEmpty())
    }

    @Test fun anAppGraphBuiltFromTextAndCategoryHubsRanks() {
        val g = BisociativeGraph()
        g.addNode(ConceptNode("cat_garden", NodeRole.MECHANISM_BRIDGE))
        for ((note, domain) in listOf("compost heap" to "home", "fermenting bread" to "kitchen", "slow code review" to "work")) {
            g.addNode(ConceptNode(note, NodeRole.CONCEPT, domain))
            g.linkMechanism(note, "cat_garden")
        }
        val ranked = g.rankCandidates(CandidateOptions(topK = 10))
        assertEquals(3, ranked.size)
        assertTrue(ranked.all { it.sharedBridges == listOf("cat_garden") })
        assertEquals(listOf("cat_garden"), ranked.first().toPairRecord().bridges)
    }

    @Test fun rejectsBadOptions() {
        assertFailsWith<IllegalArgumentException> { graph().rankCandidates(CandidateOptions(topK = -1)) }
        assertFailsWith<IllegalArgumentException> { graph().rankCandidates(CandidateOptions(maxUse = Double.NaN)) }
    }
}
