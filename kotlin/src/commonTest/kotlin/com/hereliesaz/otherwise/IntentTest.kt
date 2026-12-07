package com.hereliesaz.otherwise

import kotlin.test.*

class IntentTest {
    private val axes = listOf("tone\tdark|light", "detail\tplain|rich")
    private val options = listOf("base\ttone=light|detail=plain", "a\ttone=dark|detail=plain",
        "b\ttone=dark|detail=rich", "c\ttone=light|detail=rich", "a2\ttone=dark|detail=plain",
        "base2\ttone=light|detail=plain", "partial\ttone=dark")
    private val comparisons = listOf("dark\tbase\ta\tyes", "detail\tbase\tc\tyes", "mixed\tbase\tb\tyes",
        "dark2\ta2\tbase2\tyes", "partial\tbase\tpartial\tyes", "unverified\tbase2\ta\tno")
    private val start = listOf("1\tBASELINE\tbase\t", "2\tDISSATISFIED\tbase\t")
    private fun plan(vararg rest: String) = Intent.plan(axes, options, comparisons, start + rest)

    @Test fun dissatisfactionIsNotDirection() {
        assertEquals(listOf("STATE\tbase\topen\tEXPLORE\t", "AXIS\tdetail\tUNKNOWN\t\t0", "AXIS\ttone\tUNKNOWN\t\t0",
            "NEXT\tdark\ttone\t188722\t0", "NEXT\tdark2\ttone\t188722\t0", "NEXT\tdetail\tdetail\t188722\t0"), plan())
        assertEquals("STATE\tbase\tclosed\tHOLD\t", Intent.plan(axes, options, comparisons, start.take(1)).first())
    }

    @Test fun singleAxisVotesAndInformationGain() {
        val out = plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB")
        assertTrue("EVIDENCE\ttone\tdark\tlight\tdetail=plain\t1\t0" in out)
        assertEquals(listOf("NEXT\tdetail\tdetail\t188722\t0", "NEXT\tdark2\ttone\t143156\t1"), out.filter { it.startsWith("NEXT\t") })
        assertEquals("STATE\tbase\topen\tEXPLORE\t", out.first())
        val repeated = plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB", "5\tSHOW\tdark2\t", "6\tVOTE\tdark2\tA")
        assertTrue("EVIDENCE\ttone\tdark\tlight\tdetail=plain\t2\t0" in repeated)
        val conflict = plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB", "5\tSHOW\tdark2\t", "6\tVOTE\tdark2\tB")
        assertTrue("EVIDENCE\ttone\tdark\tlight\tdetail=plain\t1\t1" in conflict)
    }

    @Test fun outcomesAreNotAttribution() {
        val out = plan("3\tSHOW\tmixed\t", "4\tVOTE\tmixed\tB", "5\tSHOW\tpartial\t", "6\tVOTE\tpartial\tB",
            "7\tSHOW\tunverified\t", "8\tVOTE\tunverified\tB", "9\tSHOW\tdark\t")
        assertFalse(out.any { it.startsWith("EVIDENCE\t") })
        assertTrue("OUTCOME\tmixed\tB\tUNATTRIBUTED" in out)
        assertTrue("OUTCOME\tpartial\tB\tUNATTRIBUTED" in out)
        assertTrue("OUTCOME\tunverified\tB\tUNATTRIBUTED" in out)
        assertTrue("OUTCOME\tdark\tPENDING\tCURRENT" in out)
        for (vote in listOf("TIE", "NEITHER", "UNSURE", "WITHDRAW")) {
            assertFalse(plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB", "5\tVOTE\tdark\t$vote").any { it.startsWith("EVIDENCE\t") })
        }
    }

    @Test fun explicitIntentAndReopening() {
        val directed = plan("3\tREQUIRE\ttone\tdark")
        assertEquals("STATE\tbase\topen\tREFINE\ttone", directed.first())
        assertFalse(directed.any { it.startsWith("NEXT\t") })
        assertEquals("STATE\ta\tclosed\tHOLD\t", plan("3\tREQUIRE\ttone\tdark", "4\tACCEPT\ta\t").first())
        assertFailsWith<IllegalArgumentException> { plan("3\tREQUIRE\ttone\tdark", "4\tACCEPT\tbase\t") }
        val reopened = plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB", "5\tREOPEN\ttone\t", "6\tVOTE\tdark\tA")
        assertTrue("OUTCOME\tdark\tA\tHISTORICAL" in reopened)
        assertTrue("AXIS\ttone\tUNKNOWN\t\t1" in reopened)
        assertFalse(reopened.any { it.startsWith("EVIDENCE\t") })
        assertEquals("STATE\tbase\topen\tDELEGATE\t", plan("3\tDELEGATE\ttone\t", "4\tDELEGATE\tdetail\t").first())
    }

    @Test fun invalidOrContextChangedFeedbackDoesNotLeak() {
        assertFailsWith<IllegalArgumentException> { plan("3\tVOTE\tdark\tA") }
        assertFailsWith<IllegalArgumentException> { plan("2\tVOTE\tdark\tA") }
        assertFailsWith<IllegalArgumentException> { plan("3\tDISSATISFIED\ta\t") }
        assertFailsWith<IllegalArgumentException> { Intent.plan(axes, options, comparisons + "duplicate\ta\tbase\tyes", start) }
        val changed = plan("3\tSHOW\tdark\t", "4\tVOTE\tdark\tB", "5\tACCEPT\tc\t", "6\tEXPLORE\tc\t")
        assertFalse(changed.any { it.startsWith("NEXT\tdark2\t") })
        assertEquals("STATE\tc\topen\tEXPLORE\t", changed.first()) // detail comparison still has matching tone background
    }
}
