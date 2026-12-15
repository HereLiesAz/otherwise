package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The seed pack (azp/seed) is plain TSV in the engine's own formats: it must load with the engine's parsers and not collide with the library. */
class SeedPackTest {
    private fun lines(name: String) = File("../azp/seed/$name").readLines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.split('\t') }
    private val libraryIds = ConceptRows.parse(File("../data/core/library.tsv").readText()).map { it.split('\t')[0] }.toSet()

    @Test fun archetypeRowsParseAsMechanismBridges() {
        val rows = ConceptRows.parse(File("../azp/seed/system-archetypes.rows.tsv").readText())
        assertEquals(13, rows.size)
        assertTrue(rows.all { it.split('\t')[1] == "MECHANISM_BRIDGE" })
    }

    @Test fun everyArchetypeHasOneDefinitionAndTheIdsMatchTheRows() {
        val rows = ConceptRows.parse(File("../azp/seed/system-archetypes.rows.tsv").readText()).map { it.split('\t')[0] }
        val definitions = lines("system-archetypes.definitions.tsv")
        assertTrue(definitions.all { it.size == 2 && it[1].endsWith(".") && it[1].length in 40..400 }, "definition shape")
        assertEquals(rows.toSet(), definitions.map { it[0] }.toSet())
        assertEquals(definitions.size, definitions.map { it[0] }.toSet().size)
    }

    @Test fun noSeedIdCollidesWithALibraryId() {
        val ids = lines("system-archetypes.definitions.tsv").map { it[0] } + lines("rhetorical-devices.tsv").map { it[0] }
        assertEquals(emptyList(), ids.filter { it in libraryIds })
    }

    @Test fun archetypeDefinitionsFeedAPromptContext() {
        val definitions = File("../azp/seed/system-archetypes.definitions.tsv").readText()
        val gap = StructuralGap(ConceptNode("a"), ConceptNode("b"), 0.0, 0.0, listOf("shifting_the_burden"), null, true)
        val prompt = synthesisPrompt(gap, SynthesisMode.PROBLEM_SOLVING, context = PromptContext(definitions = definitions))
        assertTrue(prompt.contains("Mechanism meanings:\n- shifting_the_burden: A symptomatic remedy"), prompt)
    }

    @Test fun rhetoricalDevicesAreWellFormedAndUsableAsTheDevice() {
        val devices = lines("rhetorical-devices.tsv")
        assertEquals(40, devices.size)
        assertTrue(devices.all { it.size == 3 && Regex("[a-z_]+").matches(it[0]) && it[1].isNotBlank() && it[2].endsWith(".") })
        assertEquals(devices.size, devices.map { it[0] }.toSet().size)
        assertTrue("chiasmus" in devices.map { it[0] }, "the engine's default device is in the pack")
        for (device in devices) assertTrue(synthesisInstruction(SynthesisMode.RHETORICAL_REFRAME, device[0]).contains("device: ${device[0]}."))
    }

    @Test fun theSeedPackStaysOutOfTheBundledDataTree() {
        assertFalse(File("../data/seed").exists(), "seed files are packaged by azp/build-seed.js, not shipped in otherwise-data")
    }
}
