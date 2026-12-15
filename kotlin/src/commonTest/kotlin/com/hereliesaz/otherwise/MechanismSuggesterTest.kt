package com.hereliesaz.otherwise

import kotlin.test.*

class MechanismSuggesterTest {
    private val vocabulary = mapOf(
        "threshold" to listOf("threshold", "limen", "exceed", "tipping point"),
        "feedback_loop" to listOf("feedback", "negative feedback", "loop", "damp"),
        "buffering" to listOf("buffer", "reserve", "damp", "cushion")
    )
    private val suggester = MechanismSuggester(vocabulary)

    @Test fun suggestsAMechanismOnlyWhenTwoDistinctWordsPointToIt() {
        val found = suggester.suggest("The pressure will exceed the threshold soon.")
        assertEquals(listOf("threshold"), found.map { it.mechanism })
        assertEquals(listOf("exceed", "threshold"), found.single().matched)
    }

    @Test fun oneSharedWordIsNotAMechanism() {
        assertTrue(suggester.suggest("She crossed the threshold of the house.").isEmpty())
        assertEquals(listOf("threshold"), suggester.suggest("She crossed the threshold of the house.", minMatches = 1).map { it.mechanism })
    }

    @Test fun repeatingTheSameWordDoesNotCountTwice() {
        assertTrue(suggester.suggest("threshold threshold threshold").isEmpty())
    }

    @Test fun aLongerPhraseWinsOverTheWordsInsideIt() {
        val found = suggester.suggest("negative feedback and a loop", minMatches = 2)
        assertEquals(listOf("negative feedback", "loop"), found.single().matched.sortedByDescending { it.length })
        // "feedback" is inside "negative feedback" and is not counted separately.
        assertFalse("feedback" in found.single().matched)
    }

    @Test fun pluralsAndEdIngFormsCountButTheMatchStaysLexical() {
        assertEquals(listOf("threshold"), suggester.suggest("thresholds exceeded", minMatches = 2).map { it.mechanism })
        assertEquals(listOf("threshold"), suggester.suggest("exceeding the limen", minMatches = 2).map { it.mechanism })
        assertTrue(suggester.suggest("a thresholding tool", minMatches = 2).isEmpty())
    }

    @Test fun aWordSeveralMechanismsShareCountsForLess() {
        val found = suggester.suggest("a buffer to damp the loop", minMatches = 2)
        assertEquals(listOf("buffering", "feedback_loop"), found.map { it.mechanism })
        val buffering = found.first { it.mechanism == "buffering" }
        assertEquals(1.0 + 0.5, buffering.score, 1e-12)  // buffer 1/1 + damp 1/2
    }

    @Test fun onlyAndTopKLimitTheAnswer() {
        val text = "a buffer to damp the loop and exceed the threshold"
        assertEquals(setOf("buffering", "feedback_loop", "threshold"), suggester.suggest(text).map { it.mechanism }.toSet())
        assertEquals(listOf("threshold"), suggester.suggest(text, only = setOf("threshold")).map { it.mechanism })
        assertEquals(1, suggester.suggest(text, topK = 1).size)
        assertTrue(suggester.suggest(text, topK = 0).isEmpty())
    }

    @Test fun anAppCanSuppliedItsOwnHubVocabulary() {
        val own = MechanismSuggester(mapOf("cat_garden" to listOf("compost", "soil", "seedling")))
        assertEquals(listOf("cat_garden"), own.suggest("Turned the compost into the soil today.").map { it.mechanism })
    }

    @Test fun anEmptyVocabularyOrTextSuggestsNothing() {
        assertTrue(MechanismSuggester(emptyMap()).suggest("anything at all").isEmpty())
        assertTrue(suggester.suggest("").isEmpty())
        assertFailsWith<IllegalArgumentException> { suggester.suggest("x", minMatches = 0) }
    }

    @Test fun lexiconRowsLoadWithTheMechanismIdSpelledOutAsAWord() {
        val lexicon = "# header\nthreshold\toewn-1\tthreshold|limen\texceed-90\texceed|overcome\nfeedback_loop\toewn-2\tfeedback\t\t\n"
        val s = MechanismSuggester.fromLexicon(lexicon)
        assertEquals(listOf("threshold"), s.suggest("exceed the limen").map { it.mechanism })
        assertEquals(listOf("feedback_loop"), s.suggest("feedback and a feedback loop here").map { it.mechanism })
        assertFailsWith<IllegalArgumentException> { MechanismSuggester.fromLexicon("a\tb\tc\n") }
    }

    @Test fun suggestionsNeverChangeAGraph() {
        val graph = BisociativeGraph()
        graph.addNode(ConceptNode("note"))
        graph.addNode(ConceptNode("threshold", NodeRole.MECHANISM_BRIDGE))
        suggester.suggest("exceed the threshold")
        assertEquals(listOf("note", "threshold"), graph.concepts().map { it.id })
        assertTrue(graph.findStructuralGaps("note", requireBridge = true).isEmpty())
    }
}
