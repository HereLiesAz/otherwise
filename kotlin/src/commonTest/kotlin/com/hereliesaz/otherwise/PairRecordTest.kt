package com.hereliesaz.otherwise

import kotlin.test.*

class PairRecordTest {
    @Test fun formatsAndParsesTheCanonicalLine() {
        val record = PairRecord("loss of trust", "immune tolerance", listOf("threshold", "feedback_loop"))
        assertEquals("loss of trust × immune tolerance via threshold; feedback_loop", record.format())
        assertEquals(record, PairRecord.parse(record.format()))
        assertEquals(record, PairLine.parse(record.format()))
    }

    @Test fun aPairWithNoHubHasNoViaAndRoundTrips() {
        val record = PairRecord("a", "b")
        assertEquals("a × b", record.format())
        assertEquals(record, PairRecord.parse("a × b"))
    }

    @Test fun parseToleratesSurroundingAndHubSpacingButFormatIsCanonical() {
        val parsed = PairRecord.parse("  a × b via  h1 ;h2  ")
        assertEquals(PairRecord("a", "b", listOf("h1", "h2")), parsed)
        assertEquals("a × b via h1; h2", parsed!!.format())
    }

    @Test fun theNoPairFormRoundTripsAndIsNotARecord() {
        val none = NoPair("no shared hub")
        assertEquals("none: no shared hub", none.format())
        assertEquals(none, PairLine.parse("none: no shared hub"))
        assertEquals(none, NoPair.parse("  none:   no shared hub  "))
        assertNull(PairRecord.parse("none: no shared hub"))
        assertNull(PairLine.parse("none:"))
        assertNull(PairLine.parse("none:   "))
    }

    @Test fun malformedLinesParseToNull() {
        for (bad in listOf("", "   ", "a", "a b", "a x b", " × b", "a × ", "a × b via", "a × b via ;", "a × b via h1;;h2",
            "None: lower case only", "a × b × c")) {
            assertNull(PairLine.parse(bad), "\"$bad\" should not parse")
        }
    }

    @Test fun namesThatWouldMakeTheLineAmbiguousAreRejected() {
        assertFailsWith<IllegalArgumentException> { PairRecord("a × b", "c") }
        assertFailsWith<IllegalArgumentException> { PairRecord("a", "c via d") }
        assertFailsWith<IllegalArgumentException> { PairRecord("a", "b via", listOf("h")) }
        assertFailsWith<IllegalArgumentException> { PairRecord("a \u00D7", "b") }
        assertFailsWith<IllegalArgumentException> { PairRecord("a", "c", listOf("h;i")) }
        assertFailsWith<IllegalArgumentException> { PairRecord("a", "c", listOf("h via i")) }
        assertFailsWith<IllegalArgumentException> { PairRecord("a\nb", "c") }
        assertFailsWith<IllegalArgumentException> { PairRecord(" a", "c") }
        assertFailsWith<IllegalArgumentException> { PairRecord("", "c") }
        assertFailsWith<IllegalArgumentException> { PairRecord("none: a", "c") }
        assertFailsWith<IllegalArgumentException> { NoPair("two\nlines") }
        assertFailsWith<IllegalArgumentException> { NoPair(" ") }
    }

    @Test fun namesThatAreMerelyUnusualRoundTrip() {
        val record = PairRecord("café \"x\"", "a-b/c: d", listOf("under_score", "multi word hub"))
        assertEquals(record, PairRecord.parse(record.format()))
    }

    @Test fun toGapCarriesNoEvidenceAndGapConvertsBack() {
        val record = PairRecord("anchor", "remote", listOf("hub"))
        val gap = record.toGap()
        assertEquals("anchor", gap.nodeA.id)
        assertEquals("remote", gap.nodeB.id)
        assertEquals(listOf("hub"), gap.sharedBridges)
        assertEquals(0.0, gap.noveltyScore)
        assertNull(gap.semanticDistance)
        assertEquals(record, gap.toPairRecord())
    }

    @Test fun aRecordPromptEqualsTheGapPrompt() {
        val record = PairRecord("anchor", "remote", listOf("threshold", "buffering"))
        for (mode in SynthesisMode.entries) {
            assertEquals(synthesisPrompt(record.toGap(), mode), synthesisPrompt(record, mode))
        }
    }
}
