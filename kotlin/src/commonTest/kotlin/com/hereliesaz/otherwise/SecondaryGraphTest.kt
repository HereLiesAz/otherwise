package com.hereliesaz.otherwise

import kotlin.test.*

class SecondaryGraphTest {
    private fun space(collection: String, field: String, kind: String, vectors: Map<String, String>, nodes: List<String> = vectors.keys.sorted()) =
        EvidenceSpace(
            collection, field, kind,
            "term\tdocument_frequency\tbalanced_rate\n" + nodes.joinToString("") { "$it\t3\t0.25000000\n" },
            nodes.joinToString("") { "{\"term\": \"$it\", \"context\": {${vectors[it].orEmpty()}}}\n" })

    private fun graph() = SecondaryGraph(listOf(
        space("papers", "science--physics", "title", mapOf("wave" to "\"pulse\": 0.8, \"field\": 0.6", "echo" to "\"pulse\": 0.6, \"field\": 0.8", "rock" to "\"stone\": 1.0")),
        space("essays", "science--physics", "full_text", mapOf("wave" to "\"pulse\": 1.0", "echo" to "\"pulse\": 1.0")),
        space("music", "creative--music", "title", mapOf("wave" to "\"beat\": 1.0", "echo" to "\"beat\": 1.0")),
        space("bench", "benchmark--crossbee", "title", mapOf("wave" to "\"x\": 1.0", "echo" to "\"x\": 1.0"))
    ))

    @Test fun evidenceIsGroupedByFieldAndSourceAndNormalized() {
        val found = graph().evidence("  WAVE ", limit = 1)
        assertEquals(listOf("creative--music", "science--physics"), found.keys.toList())
        assertEquals(listOf("papers", "essays"), found.getValue("science--physics").map { it.collection })
        val papers = found.getValue("science--physics").first()
        assertEquals("wave", papers.term)
        assertEquals(3, papers.documentFrequency)
        assertEquals(0.25, papers.balancedRate)
        assertEquals(listOf(ContextTerm("pulse", 0.8)), papers.context)
        assertEquals(listOf(ContextTerm("echo", 0.96)), papers.similar)
        assertEquals("title", papers.recordKind)
    }

    @Test fun theBenchmarkAndArchiveFieldsAreExcludedUnlessCallerOverrides() {
        assertFalse("benchmark--crossbee" in graph().fields())
        val all = SecondaryGraph(listOf(space("bench", "benchmark--crossbee", "title", mapOf("wave" to "\"x\": 1.0"))), exclude = emptySet())
        assertEquals(listOf("benchmark--crossbee"), all.fields())
    }

    @Test fun unknownTermsAndZeroLimitsAreHandledAndNegativeLimitsRejected() {
        assertTrue(graph().evidence("missing").isEmpty())
        val none = graph().evidence("wave", limit = 0)
        assertTrue(none.values.flatten().all { it.context.isEmpty() && it.similar.isEmpty() })
        assertFailsWith<IllegalArgumentException> { graph().evidence("wave", limit = -1) }
        assertFailsWith<IllegalArgumentException> { graph().bridge("wave", "echo", limit = -1) }
    }

    @Test fun bridgeIsSharedContextInsideOneSpaceOnly() {
        val found = graph().bridge("wave", "echo", limit = 1)
        assertEquals(listOf("creative--music", "science--physics"), found.keys.toList())
        val papers = found.getValue("science--physics").first()
        assertEquals(0.96, papers.cosine)
        assertEquals(0.0, papers.directContext)
        assertEquals(listOf(ContextTerm("field", 0.6)), papers.sharedContext)  // pulse ties at 0.6; ties break by term
        assertEquals(1.0, found.getValue("creative--music").first().cosine)
        assertTrue(graph().bridge("wave", "wave").isEmpty())
        assertTrue(graph().bridge("wave", "rock").getValue("science--physics").all { it.collection == "papers" })
    }

    @Test fun directContextIsTheLargerWeightEitherTermHoldsForTheOther() {
        val g = SecondaryGraph(listOf(space("c", "science--x", "title", mapOf("a" to "\"b\": 0.4", "b" to "\"a\": 0.7"))))
        assertEquals(0.7, g.bridge("a", "b").getValue("science--x").first().directContext)
    }

    @Test fun forPairBridgesEveryLookupTermAndKeepsEachSideSeparate() {
        val words = mapOf("sound_wave" to "wave")
        val pair = graph().forPair("sound_wave", "echo", words, limit = 1)
        assertEquals(setOf("wave", "sound wave"), pair.anchorEvidence.keys)
        assertEquals(setOf("echo"), pair.remoteEvidence.keys)
        assertEquals(listOf("creative--music", "science--physics"), pair.bridge.keys.toList())
        assertTrue(pair.anchorEvidence.getValue("sound wave").isEmpty())
        assertEquals(2, graph().forGaps(listOf(
            StructuralGap(ConceptNode("wave"), ConceptNode("echo"), 0.0, 0.0, emptyList(), null, true),
            StructuralGap(ConceptNode("echo"), ConceptNode("wave"), 0.0, 0.0, emptyList(), null, true))).size)
    }

    @Test fun lookupTermsPreferTheCueWordThenTheSpelledOutId() {
        assertEquals(listOf("wave", "sound wave"), SecondaryGraph.terms("sound_wave", mapOf("sound_wave" to "Wave")))
        assertEquals(listOf("sound wave"), SecondaryGraph.terms("sound_wave"))
        assertEquals(listOf("wave"), SecondaryGraph.terms("wave", mapOf("wave" to "WAVE")))
        assertEquals("a b 2", SecondaryGraph.normalizeTerm("  A, b-2!! "))
    }

    @Test fun vectorsParseEscapesUnicodeAndIgnoreOtherKeys() {
        val s = EvidenceSpace("c", "science--x", "title", "term\tdocument_frequency\tbalanced_rate\ncafé\t2\t0.5\n",
            "{\"term\": \"caf\\u00e9\", \"extra\": [1, {\"k\": null}, true], \"context\": {\"a\\\"b\": 1e-1, \"c\": 2}}\n\n")
        assertEquals(mapOf("a\"b" to 0.1, "c" to 2.0), s.vectors.getValue("café"))
    }

    @Test fun badInputsFailWithAMessage() {
        assertFailsWith<IllegalArgumentException> { EvidenceSpace("c", "f", "t", "term\tdf\n", "").nodes }
        assertFailsWith<IllegalArgumentException> { EvidenceSpace("c", "f", "t", "term\tdocument_frequency\tbalanced_rate\nx\t1\t0.5\n", "{\"context\": {}}").vectors }
        assertFailsWith<IllegalArgumentException> { EvidenceSpace("c", "f", "t", "term\tdocument_frequency\tbalanced_rate\nx\t1\t0.5\n", "[1]").vectors }
        assertFailsWith<IllegalArgumentException> { SecondaryGraph(emptyList()) }
    }

    @Test fun anEmptyContextIsAKnownTermWithNoSimilarTerms() {
        val g = SecondaryGraph(listOf(space("c", "science--x", "title", mapOf("lone" to ""), nodes = listOf("lone", "other"))))
        val e = g.evidence("lone").getValue("science--x").first()
        assertTrue(e.context.isEmpty() && e.similar.isEmpty())
        assertTrue(g.evidence("other").getValue("science--x").first().context.isEmpty())
    }
}
