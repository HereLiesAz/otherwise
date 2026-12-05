package com.hereliesaz.otherwise

import kotlin.math.sqrt

/** Word vectors derived from the SWOW association graph (`data/swow/word-vectors.tsv`: `word<TAB>int,int,...`).
 *
 * Cosine ranks lay similarity of two words from how people associate to them. It is a complement to
 * the encoder embeddings, not a replacement, and like them it is evidence, never proof of a valid analogy.
 * Words outside the table are unknown, never zero.
 */
class WordVectors private constructor(private val vectors: Map<String, List<Double>>) {
    val size: Int get() = vectors.size
    val dimension: Int get() = vectors.values.first().size

    operator fun contains(word: String) = word.lowercase() in vectors

    /** The vector of [word], or null when it is not in the table. */
    fun vector(word: String): List<Double>? = vectors[word.lowercase()]

    /** Cosine similarity of two words, or null when either is unknown. */
    fun cosine(a: String, b: String): Double? {
        val d = cosineDistance(vector(a), vector(b)) ?: return null
        return 1.0 - d
    }

    companion object {
        /** Parse `word<TAB>v1,v2,...` rows; `#` lines and blanks are skipped, every vector must be integers, non-zero and of one dimension. */
        fun parse(tsv: String): WordVectors {
            val out = LinkedHashMap<String, List<Double>>()
            var dimension = -1
            for (line in tsv.lineSequence()) {
                if (line.isEmpty() || line.startsWith("#")) continue
                val f = line.split('\t')
                require(f.size == 2) { "word vector row needs 2 fields: ${line.take(40)}" }
                val values = f[1].split(',').map { it.toInt().toDouble() }
                require(values.any { it != 0.0 }) { "vector for ${f[0]} must be non-zero" }
                if (dimension < 0) dimension = values.size
                require(values.size == dimension) { "vector for ${f[0]} has dimension ${values.size}, expected $dimension" }
                if (f[0] !in out) out[f[0]] = values
            }
            require(out.isNotEmpty()) { "No word vectors found" }
            return WordVectors(out)
        }
    }
}

/** `id<TAB>v1,v2,...` rows (the `wordVectors` input of the ranker) for every non-bridge concept whose cue word is in [vectors].
 * [words] is `id<TAB>word` text and [rows] are concept rows. Concepts without a cue word or a vector are omitted (unknown, not zero).
 */
fun wordVectorRows(vectors: WordVectors, words: String, rows: List<String>): List<String> {
    val cue = words.lines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.split('\t') }
        .filter { it.size >= 2 }.associate { it[0] to it[1].lowercase() }
    val out = mutableListOf<String>()
    for (row in rows) {
        val f = row.split('\t')
        if (f[1] == "MECHANISM_BRIDGE") continue
        val v = cue[f[0]]?.let { vectors.vector(it) } ?: continue
        out.add("${f[0]}\t${v.joinToString(",") { it.toInt().toString() }}")
    }
    return out
}
