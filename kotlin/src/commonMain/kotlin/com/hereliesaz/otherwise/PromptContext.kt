package com.hereliesaz.otherwise

/** Words for one mechanism: WordNet terms and VerbNet verbs. */
data class LexiconEntry(val terms: List<String>, val verbs: List<String>)

/** Reference text a synthesis prompt can carry beyond the bare mechanism names.
 * Inputs are the raw TSV texts (definitions: `id<TAB>text`; lexicon: the otherwise lexicon.tsv;
 * norms: `word<TAB>zipf`; idioms: `idiom<TAB>meaning<TAB>bridge:cosine|bridge:cosine|...`). They are parsed lazily, so a mode that does not need norms never reads them.
 */
class PromptContext(
    private val definitions: String = "",
    private val lexicon: String = "",
    private val norms: String = "",
    private val idioms: String = "",
    private val idiomMinCosine: Double = 0.4
) {
    private val meanings: Map<String, String> by lazy {
        tsvLines(definitions).mapNotNull { f -> if (f.size >= 2) f[0] to f[1] else null }.toMap()
    }
    private val words: Map<String, LexiconEntry> by lazy {
        tsvLines(lexicon).filter { it.size >= 5 }.associate { f ->
            f[0] to LexiconEntry(f[2].split('|').filter { it.isNotEmpty() }, f[4].split('|').filter { it.isNotEmpty() })
        }
    }
    private val frequency: Map<String, Double> by lazy {
        tsvLines(norms).mapNotNull { f -> f.getOrNull(1)?.toDoubleOrNull()?.let { f[0].lowercase() to it } }.toMap()
    }

    private class Idiom(val text: String, val meaning: String, val cosines: Map<String, Double>)
    private val idiomRows: List<Idiom> by lazy {
        tsvLines(idioms).filter { it.size >= 3 }.map { f ->
            Idiom(f[0], f[1].substringBefore(';'), f[2].split('|').mapNotNull { x ->
                val i = x.lastIndexOf(':'); if (i <= 0) null else x.substring(0, i) to (x.substring(i + 1).toDoubleOrNull() ?: return@mapNotNull null)
            }.toMap())
        }
    }

    /** Most familiar words first (norms), words without a norm last in their original order. */
    private fun familiar(list: List<String>): List<String> =
        if (frequency.isEmpty()) list else list.sortedByDescending { frequency[it.lowercase()] ?: Double.NEGATIVE_INFINITY }

    /** The reference blocks for [bridges], or an empty string when there is nothing to add.
     * IMAGE_PREMISE gets mechanism meanings only: its instruction forbids requiring either domain's
     * vocabulary, so no word lists or idioms are offered. At most [maxBridges] mechanisms are described.
     */
    fun blocks(bridges: List<String>, mode: SynthesisMode, maxBridges: Int = 4): String {
        val chosen = bridges.filter { it.isNotEmpty() }.take(maxBridges)
        val out = mutableListOf<String>()
        val described = chosen.mapNotNull { b -> meanings[b]?.let { "- $b: $it" } }
        if (described.isNotEmpty()) out.add("Mechanism meanings:\n" + described.joinToString("\n"))
        if (mode == SynthesisMode.IMAGE_PREMISE) return out.joinToString("\n")
        val lexical = chosen.mapNotNull { b ->
            val entry = words[b] ?: return@mapNotNull null
            val terms = familiar(entry.terms).take(10).joinToString(", ")
            val verbs = familiar(entry.verbs).take(10).joinToString(", ")
            "- $b: $terms" + if (verbs.isNotEmpty()) "; verbs: $verbs" else ""
        }
        if (lexical.isNotEmpty()) out.add("Lexical material (WordNet, VerbNet; optional vocabulary for the mechanisms, use only what helps):\n" + lexical.joinToString("\n"))
        if (mode == SynthesisMode.CREATIVE_WRITING || mode == SynthesisMode.RHETORICAL_REFRAME) {
            val lines = chosen.mapNotNull { b ->
                val hits = idiomRows.mapNotNull { r -> r.cosines[b]?.takeIf { it >= idiomMinCosine }?.let { r to it } }
                    .sortedByDescending { it.second }
                    .distinctBy { it.first.text.lowercase() } // one slot per idiom, whatever its capitalisation
                    .take(4)
                if (hits.isEmpty()) null
                else "- $b: " + hits.joinToString("; ") { (r, _) -> "\"${r.text}\"" + if (r.meaning.isNotEmpty()) " (${r.meaning})" else "" }
            }
            if (lines.isNotEmpty()) out.add("Idioms (IdiomKB, matched to each mechanism by embedding at cosine >= ${decimal(idiomMinCosine)}; noisy, optional, use only a fit):\n" + lines.joinToString("\n"))
        }
        return out.joinToString("\n")
    }

    private companion object {
        /** JS prints a whole double as "1"; the JVM and the Python port print "1.0". */
        fun decimal(value: Double): String = value.toString().let { if (value % 1.0 == 0.0 && '.' !in it && 'E' !in it) "$it.0" else it }

        fun tsvLines(text: String): List<List<String>> =
            text.lines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.split('\t') }
    }
}
