package com.hereliesaz.otherwise

/** A mechanism the text may express, with the words that point to it. This is a suggestion, never an assertion: nothing here links a
 * concept to a mechanism. A caller shows or confirms it, then calls [BisociativeGraph.linkMechanism] itself.
 *
 * [matched] are the distinct vocabulary words found in the text (a longer phrase wins over the words inside it). [score] is the sum
 * over those words of `1 / (number of mechanisms that list the word)`, so a word several mechanisms share counts for less.
 */
data class MechanismSuggestion(val mechanism: String, val score: Double, val matched: List<String>)

/** Suggests typed mechanisms (MECHANISM_BRIDGE ids) for a text from a word list per mechanism.
 *
 * "A shared word is not a mechanism": one matching word is not enough, so a mechanism needs at least [minMatches] distinct words
 * (default 2) before it is suggested, and the result carries the words so a person can judge. The match is lexical (lowercase words,
 * a plain plural or `-ed`/`-ing` form of a listed word counts); it does not understand the text, and it cannot know whether the
 * mechanism is actually at work. Pure and deterministic: no model, no network, no data of its own.
 *
 * The vocabulary is the caller's. The bundled `core/lexicon.tsv` (WordNet terms and VerbNet verbs per library mechanism) loads with
 * [fromLexicon]; an app with its own hubs passes its own words with the constructor.
 */
class MechanismSuggester(vocabulary: Map<String, List<String>>) {
    private val phrases: Map<List<String>, Set<String>>
    private val owners: Map<String, Int>
    private val longest: Int

    init {
        val byPhrase = LinkedHashMap<List<String>, MutableSet<String>>()
        for ((mechanism, words) in vocabulary) {
            require(mechanism.isNotBlank()) { "blank mechanism id" }
            for (word in words) {
                val tokens = tokens(word)
                if (tokens.isNotEmpty()) byPhrase.getOrPut(tokens) { linkedSetOf() }.add(mechanism)
            }
        }
        phrases = byPhrase
        owners = byPhrase.entries.associate { it.key.joinToString(" ") to it.value.size }
        longest = byPhrase.keys.maxOfOrNull { it.size } ?: 0
    }

    /** Up to [topK] mechanisms ordered by score, then id, each with at least [minMatches] distinct matched words.
     * [only] limits the answer to those mechanism ids (for example the hubs an app already has).
     */
    fun suggest(text: String, topK: Int = 5, minMatches: Int = 2, only: Set<String>? = null): List<MechanismSuggestion> {
        require(topK >= 0 && minMatches >= 1)
        if (longest == 0 || topK == 0) return emptyList()
        val found = LinkedHashSet<List<String>>()
        val words = tokens(text)
        var i = 0
        while (i < words.size) {
            var advanced = false
            for (size in minOf(longest, words.size - i) downTo 1) {
                val match = matchAt(words, i, size)
                if (match != null) { found.add(match); i += size; advanced = true; break }
            }
            if (!advanced) i++
        }
        val matched = LinkedHashMap<String, MutableList<String>>()
        for (phrase in found) for (mechanism in phrases.getValue(phrase)) if (only == null || mechanism in only) matched.getOrPut(mechanism) { mutableListOf() }.add(phrase.joinToString(" "))
        return matched.mapValues { distinctWords(it.value) }.filter { it.value.size >= minMatches }
            .map { (mechanism, hits) -> MechanismSuggestion(mechanism, hits.sumOf { 1.0 / owners.getValue(it) }, hits.sorted()) }
            .sortedWith(compareByDescending<MechanismSuggestion> { it.score }.thenBy { it.mechanism })
            .take(topK)
    }

    /** The vocabulary phrase equal to words[start, start+size) after folding the last word, or null. */
    private fun matchAt(words: List<String>, start: Int, size: Int): List<String>? {
        val head = words.subList(start, start + size - 1)
        for (last in forms(words[start + size - 1])) {
            val phrase = head + last
            if (phrase in phrases) return phrase
        }
        return null
    }

    /** Drop inflections of a word already counted: "buffer" and "buffering" are one word, not two. */
    private fun distinctWords(phrases: List<String>): List<String> {
        val kept = mutableListOf<List<String>>()
        for (phrase in phrases.sorted().map { it.split(' ') }) {
            val stems = forms(phrase.last())
            if (kept.none { it.dropLast(1) == phrase.dropLast(1) && forms(it.last()).any(stems::contains) }) kept.add(phrase)
        }
        return kept.map { it.joinToString(" ") }
    }

    /** The word and the base forms a plain plural or `-ed`/`-ing` suffix could hide. */
    private fun forms(word: String): List<String> {
        val out = mutableListOf(word)
        for (suffix in listOf("ing", "ed", "es", "s")) if (word.endsWith(suffix) && word.length - suffix.length >= 3) {
            val stem = word.removeSuffix(suffix)
            out.add(stem)
            if (suffix == "ing" || suffix == "ed") out.add(stem + "e")
        }
        return out
    }

    companion object {
        /** From `core/lexicon.tsv` text: `mechanism<TAB>synsets<TAB>terms|...<TAB>classes<TAB>verbs|...`; the id itself, spelled out, is a word too. */
        fun fromLexicon(lexiconTsv: String): MechanismSuggester {
            val vocabulary = LinkedHashMap<String, List<String>>()
            for (line in lexiconTsv.lines()) {
                if (line.isBlank() || line.startsWith("#")) continue
                val f = line.split('\t')
                require(f.size >= 5) { "lexicon row needs 5 tab-separated fields: $line" }
                vocabulary[f[0]] = (listOf(f[0].replace('_', ' ')) + f[2].split('|') + f[4].split('|')).filter { it.isNotBlank() }
            }
            return MechanismSuggester(vocabulary)
        }

        private fun tokens(text: String): List<String> = Regex("[a-z0-9]+").findAll(text.lowercase()).map { it.value }.toList()
    }
}
