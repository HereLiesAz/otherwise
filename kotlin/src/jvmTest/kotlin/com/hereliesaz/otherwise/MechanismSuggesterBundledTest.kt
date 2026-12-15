package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The bundled lexicon drives the suggester: real library mechanisms come back, with the words that matched. */
class MechanismSuggesterBundledTest {
    private val suggester = MechanismSuggester.fromLexicon(File("../data/core/lexicon.tsv").readText())

    @Test fun aNoteAboutCrossingALevelSuggestsThreshold() {
        val found = suggester.suggest("Once the load can exceed the threshold, the beam fails.")
        assertTrue(found.any { it.mechanism == "threshold" && "threshold" in it.matched && "exceed" in it.matched }, found.toString())
    }

    @Test fun everySuggestionIsAMechanismOfTheLibrary() {
        val library = ConceptRows.parse(File("../data/core/library.tsv").readText()).map { it.split('\t') }
            .filter { it[1] == "MECHANISM_BRIDGE" }.map { it[0] }.toSet()
        val found = suggester.suggest("Negative feedback and regeneration restore balance; the cache and the buffer smooth the load.", topK = 50)
        assertTrue(found.isNotEmpty(), "no suggestions")
        assertEquals(setOf("feedback_loop", "buffering"), found.map { it.mechanism }.toSet(), found.toString())
        assertTrue(found.all { it.mechanism in library && it.matched.size >= 2 }, found.toString())
    }

    @Test fun plainProseWithNoMechanismVocabularyYieldsNothing() {
        assertTrue(suggester.suggest("Bought milk and eggs on the way home.").isEmpty())
    }
}
