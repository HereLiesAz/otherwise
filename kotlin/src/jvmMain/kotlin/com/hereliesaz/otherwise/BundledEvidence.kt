package com.hereliesaz.otherwise

/**
 * The research evidence that ships inside the JVM data artifact: observed term graphs and sparse context vectors (no text)
 * from every current research run. Runs a newer run replaced (`derived-superseded.txt`) are not bundled.
 *
 * `evidence/index.tsv` lists one `collection<TAB>field<TAB>recordKind` row per space; `evidence/<collection>/<field>/`
 * holds its `nodes.tsv` and `vectors.jsonl`. Node tables are read here; each space's vectors are read the first time a
 * term of that space is looked up.
 */
object BundledEvidence {
    private const val ROOT = "evidence"

    /** Every bundled space as a [SecondaryGraph]. [loader] defaults to this library's class loader. */
    fun load(loader: ClassLoader = BundledEvidence::class.java.classLoader): SecondaryGraph = SecondaryGraph(spaces(loader))

    /** The bundled spaces, for callers that want to filter or combine them before building a graph. */
    fun spaces(loader: ClassLoader = BundledEvidence::class.java.classLoader): List<EvidenceSpace> {
        fun text(path: String): String =
            (loader.getResourceAsStream(path) ?: error("bundled evidence file missing: $path")).use { it.readBytes().toString(Charsets.UTF_8) }
        return text("$ROOT/index.tsv").lines().filter { it.isNotBlank() }.map { row ->
            val (collection, field, kind) = row.split('\t')
            val base = "$ROOT/$collection/$field"
            EvidenceSpace(collection, field, kind, text("$base/nodes.tsv")) { text("$base/vectors.jsonl") }
        }
    }
}
