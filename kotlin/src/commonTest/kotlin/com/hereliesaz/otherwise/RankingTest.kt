package com.hereliesaz.otherwise

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class RankingTest {
    private val rows = listOf(
        "threshold\tMECHANISM_BRIDGE\t\t",
        "t\tPROBLEM_TENSION\tsocial\tthreshold",
        "v1\tDOMAIN_VEHICLE\tbiology\tthreshold",
        "v2\tDOMAIN_VEHICLE\tphysics\tthreshold",
    )

    @Test
    fun everyTensionToVehiclePairIsRankedWithItsObservedCount() {
        val ranked = rankAssociationRows(rows, listOf("t\tv1"))
        assertEquals(2, ranked.size)
        val observed = ranked.associate { line -> line.split('\t').let { it[1] to it[3].toDouble() } }
        assertEquals(1.0, observed.getValue("v1"))
        assertEquals(0.0, observed.getValue("v2"))
    }

    @Test
    fun theLeastUsedPairComesFirst() {
        val ranked = rankAssociationRows(rows, listOf("t\tv1"))
        assertTrue(ranked.first().startsWith("t\tv2\t"), "the pair never used should lead, was ${ranked.first()}")
    }

    @Test
    fun malformedRowsAreRefused() {
        val failed = runCatching { rankAssociationRows(listOf("only\ttwo"), emptyList()) }.isFailure
        assertTrue(failed)
    }
}
