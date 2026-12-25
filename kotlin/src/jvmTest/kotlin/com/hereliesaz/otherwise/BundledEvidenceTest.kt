package com.hereliesaz.otherwise

import java.io.File
import kotlin.test.*

/** The JVM artifact carries every current research run and none a newer run replaced. */
class BundledEvidenceTest {
    private val derived = File("../research/corpora/derived")
    private val retired = File("../research/corpora/derived-superseded.txt").readLines()
        .map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }.toSet()

    /** Collections that have at least one field graph (nodes and vectors) on disk and are not superseded. */
    private val onDisk = derived.listFiles { f -> f.isDirectory && f.name !in retired }!!
        .filter { run -> run.listFiles { f -> f.isDirectory && File(f, "nodes.tsv").isFile && File(f, "vectors.jsonl").isFile }!!.isNotEmpty() }
        .map { it.name }.toSet()

    @Test fun everyCurrentRunIsBundled() {
        val bundled = BundledEvidence.spaces().map { it.collection }.toSet()
        assertEquals(onDisk, bundled)
    }

    @Test fun noSupersededRunIsBundled() {
        val bundled = BundledEvidence.spaces().map { it.collection }.toSet()
        assertTrue(retired.isNotEmpty())
        assertEquals(emptySet(), bundled intersect retired)
    }

    @Test fun everyFieldGraphOfARunIsBundled() {
        val expected = onDisk.sumOf { run ->
            derived.resolve(run).listFiles { f -> f.isDirectory && File(f, "nodes.tsv").isFile && File(f, "vectors.jsonl").isFile }!!.size
        }
        assertEquals(expected, BundledEvidence.spaces().size)
    }

    @Test fun theGraphAnswersLikeOneBuiltFromTheFiles() {
        val bundled = BundledEvidence.load()
        val run = "ai-arxiv-2026-12"
        val fromFiles = SecondaryGraph(derived.resolve(run).listFiles { f -> f.isDirectory && File(f, "nodes.tsv").isFile }!!.map { field ->
            EvidenceSpace(run, field.name, "title", File(field, "nodes.tsv").readText(), File(field, "vectors.jsonl").readText())
        })
        val term = "learning"
        val a = bundled.evidence(term).filterValues { rows -> rows.any { it.collection == run } }.keys
        val b = fromFiles.evidence(term).keys
        assertTrue(b.isNotEmpty(), "term not in the run's fields")
        assertEquals(b, a)
        assertTrue(bundled.fields().size > 40, bundled.fields().toString())
    }
}
