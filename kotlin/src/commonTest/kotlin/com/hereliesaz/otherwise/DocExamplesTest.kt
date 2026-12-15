package com.hereliesaz.otherwise

import kotlin.test.*

/** The Kotlin snippets in docs/USAGE.md and kotlin/README.md, run as written (the repository's rule: doc examples are run before they are committed). */
class DocExamplesTest {
    @Test fun appGraphToPairLineToPrompt() {
        val graph = BisociativeGraph()
        graph.addNode(ConceptNode("loss of trust", NodeRole.PROBLEM_TENSION, "social"))
        graph.addNode(ConceptNode("immune tolerance", NodeRole.DOMAIN_VEHICLE, "immunology"))
        graph.addNode(ConceptNode("threshold", NodeRole.MECHANISM_BRIDGE))
        graph.linkMechanism("loss of trust", "threshold")
        graph.linkMechanism("immune tolerance", "threshold")

        val ranked = graph.rankCandidates(CandidateOptions(anchorRole = NodeRole.PROBLEM_TENSION, topK = 5))
        val line = ranked.first().toPairRecord().format()
        assertEquals("loss of trust × immune tolerance via threshold", line)
        val record = PairLine.parse(line) as PairRecord
        val prompt = synthesisPrompt(record, SynthesisMode.CREATIVE_WRITING, PromptOptions(untrustedText = true))
        assertTrue(prompt.contains("Anchor: \"loss of trust\""))
        assertEquals(NoPair("nothing shares a hub"), PairLine.parse("none: nothing shares a hub"))
    }
}
