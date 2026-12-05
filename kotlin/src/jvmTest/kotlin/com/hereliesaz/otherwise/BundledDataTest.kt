package com.hereliesaz.otherwise

import com.hereliesaz.otherwise.data.OtherwiseData
import kotlin.test.Test
import kotlin.test.assertTrue

/** A consumer that depends only on the engine artifact must get SWOW, the idioms and the licence texts. */
class BundledDataTest {
    @Test fun swowShips() = assertTrue(OtherwiseData.lines("swow/edges.tsv").size > 200_000)
    @Test fun idiomsShip() = assertTrue(OtherwiseData.lines("idioms/idioms.tsv").size > 1_000)
    @Test fun libraryShips() = assertTrue(OtherwiseData.lines("core/library.tsv").isNotEmpty())
    @Test fun licencesShip() = assertTrue(OtherwiseData.text("CC-BY-NC-ND-3.0.txt").contains("Creative Commons"))
}
