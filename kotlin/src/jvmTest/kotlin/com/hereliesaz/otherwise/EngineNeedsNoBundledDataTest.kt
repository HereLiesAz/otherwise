package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The engine's own code must never read the bundled data module (SWOW, idioms). An app that excludes `otherwise-data`
 * (docs/DATASETS.md) then still links and runs; remoteness and word vectors are inputs the caller injects.
 */
class EngineNeedsNoBundledDataTest {
    @Test fun noEngineSourceReferencesTheDataModule() {
        val offenders = listOf("src/commonMain", "src/jsMain").flatMap { dir ->
            File(dir).walkTopDown().filter { it.isFile && it.extension == "kt" && it.readText().contains("otherwise.data") }.map { it.path }.toList()
        }
        assertEquals(emptyList(), offenders)
    }

    @Test fun rankingPromptsAndSuggestionsRunWithNothingInjected() {
        val graph = BisociativeGraph()
        graph.addNode(ConceptNode("a", NodeRole.PROBLEM_TENSION, "x"))
        graph.addNode(ConceptNode("b", NodeRole.DOMAIN_VEHICLE, "y"))
        graph.addNode(ConceptNode("m", NodeRole.MECHANISM_BRIDGE))
        graph.linkMechanism("a", "m"); graph.linkMechanism("b", "m")
        val ranked = graph.rankCandidates(CandidateOptions(remotenessWeight = 0.5))  // a weight with no costs injected adds nothing
        assertEquals(listOf("a" to "b"), ranked.map { it.nodeA.id to it.nodeB.id })
        assertNull(ranked.single().associativeCost)
        assertNull(ranked.single().semanticDistance)
        assertEquals(graph.findStructuralGaps("a", NodeRole.DOMAIN_VEHICLE).single().noveltyScore, ranked.single().noveltyScore, 1e-12)
        assertTrue(synthesisPrompt(ranked.single(), SynthesisMode.PROBLEM_SOLVING, context = PromptContext()).contains("Shared mechanisms: m"))
    }
}
