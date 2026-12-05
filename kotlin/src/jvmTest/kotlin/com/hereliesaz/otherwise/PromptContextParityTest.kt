package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The lexical material for the bundled data must match what the otherwise skill printed
 * (tests/fixtures/prompt-*-golden.txt). The skill lists mechanisms in lexicon-file order and Kotlin in
 * the order the gap gives them, so the per-mechanism lines are compared as sets.
 */
class PromptContextParityTest {
    private val lexicon = File("../data/core/lexicon.tsv").readText()
    private val norms = File("../data/norms/norms.tsv").readText()
    private val bridges = listOf("buffering", "synchronization", "threshold")
    private val gap = StructuralGap(ConceptNode("surge_then_lull"), ConceptNode("mast_seeding"), 1.0, 0.0, bridges, null, true)

    private fun check(goldenFile: String, mode: SynthesisMode, context: PromptContext) {
        val golden = File("../tests/fixtures/$goldenFile").readLines().filter { it.isNotBlank() }
        val actual = synthesisPrompt(gap, mode, context = context).lines().filter { it.isNotBlank() }
        assertEquals(golden.take(4), actual.take(4))
        assertEquals(golden.drop(4).toSet(), actual.drop(4).toSet())
    }

    @Test fun lexicalMaterialWithNormsMatchesTheSkill() =
        check("prompt-with-norms-golden.txt", SynthesisMode.PROBLEM_SOLVING, PromptContext(lexicon = lexicon, norms = norms))

    @Test fun lexicalMaterialWithoutNormsMatchesTheSkill() =
        check("prompt-no-norms-golden.txt", SynthesisMode.CREATIVE_WRITING, PromptContext(lexicon = lexicon))

    @Test fun idiomsMatchTheSkillForTheWritingModes() {
        val gap4 = StructuralGap(ConceptNode("surge_then_lull"), ConceptNode("mast_seeding"), 1.0, 0.0,
            listOf("buffering", "synchronization", "threshold", "friction"), null, true)
        val golden = File("../tests/fixtures/prompt-creative-idioms-golden.txt").readLines().filter { it.isNotBlank() }
        val context = PromptContext(lexicon = lexicon, idioms = File("../data/idioms/idioms.tsv").readText())
        val actual = synthesisPrompt(gap4, SynthesisMode.CREATIVE_WRITING, context = context).lines().filter { it.isNotBlank() }
        assertEquals(golden.take(4), actual.take(4))
        assertEquals(golden.drop(4).toSet(), actual.drop(4).toSet())
        assertTrue(actual.any { it.startsWith("Idioms (IdiomKB") })
    }

    @Test fun imagePremiseMatchesTheGoldenFile() {
        val context = PromptContext(File("../data/core/definitions.tsv").readText(), lexicon, norms, File("../data/idioms/idioms.tsv").readText())
        val golden = File("../tests/fixtures/prompt-image-premise-golden.txt").readText().trimEnd('\n')
        assertEquals(golden, synthesisPrompt(gap, SynthesisMode.IMAGE_PREMISE, context = context))
    }

    @Test fun everyMechanismHasADefinitionInTheBundledData() {
        val defined = File("../data/core/definitions.tsv").readLines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.substringBefore('\t') }.toSet()
        val library = ConceptRows.parse(File("../data/core/library.tsv").readText()).map { it.split('\t') }.filter { it[1] == "MECHANISM_BRIDGE" }.map { it[0] }
        assertTrue(defined.containsAll(library))
    }
}
