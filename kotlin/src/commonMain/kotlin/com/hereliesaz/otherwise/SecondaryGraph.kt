package com.hereliesaz.otherwise

import kotlin.math.floor
import kotlin.math.sqrt

/** Secondary research evidence: observed term graphs and sparse context vectors (port of `otherwise.secondary`).
 *
 * Inputs are the raw texts of one field's `nodes.tsv` and `vectors.jsonl` from `research/corpora/corpus_graph.py`; nothing here reads a
 * file or the network, so a caller loads the texts however its platform does. Results are document-level co-occurrence evidence,
 * grouped by field, each space capped at the same `limit` whatever its size. It never alters a ranking and asserts no mechanism.
 * Every source keeps its own context space: vectors from different sources are compared only inside their own space.
 *
 * The JVM artifact bundles the research graphs (`BundledEvidence`); on other platforms the caller supplies them.
 */
class EvidenceSpace(
    val collection: String,
    val field: String,
    val recordKind: String,
    nodesTsv: String,
    private val vectorsSource: () -> String
) {
    /** Text inputs, as before: the vectors are parsed on first use. */
    constructor(collection: String, field: String, recordKind: String, nodesTsv: String, vectorsJsonl: String) :
        this(collection, field, recordKind, nodesTsv, { vectorsJsonl })

    /** term -> (document frequency, balanced rate). */
    internal val nodes: Map<String, Pair<Int, Double>> = parseNodes(nodesTsv)
    /** Read and parsed only when a term of this space is looked up, so a large bundle costs memory only where it is used. */
    internal val vectors: Map<String, Map<String, Double>> by lazy { parseVectors(vectorsSource()) }
    /** Vector lengths, computed once per space. */
    internal val norms: Map<String, Double> by lazy { vectors.mapValues { (_, v) -> sqrt(v.values.sumOf { it * it }) } }

    private companion object {
        fun parseNodes(text: String): Map<String, Pair<Int, Double>> {
            val rows = text.lines().filter { it.isNotBlank() }
            if (rows.isEmpty()) return emptyMap()
            val header = rows[0].split('\t')
            val term = header.indexOf("term")
            val frequency = header.indexOf("document_frequency")
            val rate = header.indexOf("balanced_rate")
            require(term >= 0 && frequency >= 0 && rate >= 0) { "nodes.tsv needs term, document_frequency and balanced_rate columns" }
            val out = LinkedHashMap<String, Pair<Int, Double>>()
            for (row in rows.drop(1)) {
                val f = row.split('\t')
                require(f.size > maxOf(term, frequency, rate)) { "nodes.tsv row has too few fields: $row" }
                out[f[term]] = f[frequency].toInt() to f[rate].toDouble()
            }
            return out
        }

        fun parseVectors(text: String): Map<String, Map<String, Double>> {
            val out = LinkedHashMap<String, Map<String, Double>>()
            for (line in text.lines()) {
                if (line.isBlank()) continue
                val row = MiniJson.parseObject(line)
                val term = row["term"] as? String ?: throw IllegalArgumentException("vectors.jsonl line has no term: $line")
                @Suppress("UNCHECKED_CAST")
                val context = (row["context"] as? Map<String, Any?>).orEmpty().mapValues { (it.value as Number).toDouble() }
                out[term] = context
            }
            return out
        }
    }
}

/** A weighted context term, weight rounded to six places as the Python engine reports it. */
data class ContextTerm(val term: String, val weight: Double)

/** What one space records about a term: how often, its strongest context and its most similar terms. */
data class TermEvidence(
    val collection: String,
    val recordKind: String,
    val term: String,
    val documentFrequency: Int,
    val balancedRate: Double,
    val context: List<ContextTerm>,
    val similar: List<ContextTerm>
)

/** Context two terms share inside one space. [cosine] is of their context vectors; [directContext] is the larger weight either holds for the other. */
data class BridgeEvidence(
    val collection: String,
    val recordKind: String,
    val first: String,
    val second: String,
    val cosine: Double,
    val directContext: Double,
    val sharedContext: List<ContextTerm>
)

/** Evidence for one ranked pair: shared context per field, and each side's own evidence per lookup term (see [SecondaryGraph.forPair]). */
data class PairEvidence(
    val anchor: String,
    val remote: String,
    val bridge: Map<String, List<BridgeEvidence>>,
    val anchorEvidence: Map<String, Map<String, List<TermEvidence>>>,
    val remoteEvidence: Map<String, Map<String, List<TermEvidence>>>
)

class SecondaryGraph(spaces: List<EvidenceSpace>, exclude: Set<String> = EXCLUDED_FIELDS) {
    private val spaces: List<EvidenceSpace> = spaces.filter { it.field !in exclude }

    init {
        require(this.spaces.isNotEmpty()) { "no evidence spaces (after excluding ${exclude.sorted().joinToString(", ")})" }
    }

    fun fields(): List<String> = spaces.map { it.field }.distinct().sorted()

    /** Observed frequency, strongest context terms and most similar terms for [term], per field. Fields are sorted; a field with several sources lists each. */
    fun evidence(term: String, limit: Int = 5): Map<String, List<TermEvidence>> {
        require(limit >= 0) { "limit must be nonnegative" }
        val wanted = normalizeTerm(term)
        val found = LinkedHashMap<String, MutableList<TermEvidence>>()
        for (space in spaces) {
            val (frequency, rate) = space.nodes[wanted] ?: continue
            val vector = space.vectors[wanted].orEmpty()
            // A vector sharing no context term has cosine 0 and is never listed, so skip it outright.
            val similar = if (vector.isEmpty()) emptyList() else space.vectors.entries
                .filter { (key, other) -> key != wanted && vector.keys.any(other::containsKey) }
                .map { it.key to cosine(vector, it.value, space.norm(wanted) * space.norm(it.key)) }.filter { it.second > 0 }
            found.getOrPut(space.field) { mutableListOf() }.add(
                TermEvidence(space.collection, space.recordKind, wanted, frequency, rate, top(vector.entries.map { it.key to it.value }, limit), top(similar, limit)))
        }
        return found.byField()
    }

    /** Context shared by two terms inside the same space; spaces lacking either term are skipped. */
    fun bridge(first: String, second: String, limit: Int = 5): Map<String, List<BridgeEvidence>> {
        require(limit >= 0) { "limit must be nonnegative" }
        val a = normalizeTerm(first)
        val b = normalizeTerm(second)
        val found = LinkedHashMap<String, MutableList<BridgeEvidence>>()
        for (space in spaces) {
            if (a == b || a !in space.nodes || b !in space.nodes) continue
            val va = space.vectors[a].orEmpty()
            val vb = space.vectors[b].orEmpty()
            val shared = va.keys.intersect(vb.keys).map { it to minOf(va.getValue(it), vb.getValue(it)) }
            found.getOrPut(space.field) { mutableListOf() }.add(
                BridgeEvidence(space.collection, space.recordKind, a, b, rounded(cosine(va, vb, space.norm(a) * space.norm(b))),
                    rounded(maxOf(va[b] ?: 0.0, vb[a] ?: 0.0)), top(shared, limit)))
        }
        return found.byField()
    }

    /** Evidence for a pair of concept ids, as the Python `rank` evidence section builds it: lookup terms for each id come from
     * [terms] (its cue word if [words] has one, then its spelled-out id), every anchor term is bridged to every remote term, and each term's own evidence is kept.
     */
    fun forPair(anchor: String, remote: String, words: Map<String, String> = emptyMap(), limit: Int = 5): PairEvidence =
        pair(anchor, remote, words, limit) { evidence(it, limit) }

    /** Evidence for each gap, in order. */
    fun forGaps(gaps: List<StructuralGap>, words: Map<String, String> = emptyMap(), limit: Int = 5): List<PairEvidence> {
        val memo = HashMap<String, Map<String, List<TermEvidence>>>() // a term recurs across many pairs
        return gaps.map { pair(it.nodeA.id, it.nodeB.id, words, limit) { term -> memo.getOrPut(term) { evidence(term, limit) } } }
    }

    private fun pair(anchor: String, remote: String, words: Map<String, String>, limit: Int, own: (String) -> Map<String, List<TermEvidence>>): PairEvidence {
        val anchorTerms = terms(anchor, words)
        val remoteTerms = terms(remote, words)
        val shared = LinkedHashMap<String, MutableList<BridgeEvidence>>()
        for (a in anchorTerms) for (b in remoteTerms) for ((field, hits) in bridge(a, b, limit)) shared.getOrPut(field) { mutableListOf() }.addAll(hits)
        return PairEvidence(anchor, remote, shared.byField(), anchorTerms.associateWith(own), remoteTerms.associateWith(own))
    }

    private fun EvidenceSpace.norm(term: String) = norms[term] ?: 0.0

    companion object {
        /** A benchmark topic is not a scientific field and archival catalogue records are not creative work; the research index excludes both. */
        val EXCLUDED_FIELDS: Set<String> = setOf("benchmark--crossbee", "creative--archives_and_libraries")

        private fun <T> MutableMap<String, MutableList<T>>.byField(): Map<String, List<T>> =
            entries.sortedBy { it.key }.associate { it.key to it.value.toList() }

        /** Normalize as the corpus builder does: lowercase alphanumeric words joined by one space. */
        fun normalizeTerm(term: String): String = Regex("[a-z0-9]+").findAll(term.lowercase()).joinToString(" ") { it.value }

        /** Candidate lookup terms for a concept id: its cue word if [words] knows one, then its spelled-out id, without repeats. */
        fun terms(identifier: String, words: Map<String, String> = emptyMap()): List<String> =
            listOfNotNull(words[identifier]?.let(::normalizeTerm), normalizeTerm(identifier.replace('_', ' '))).filter { it.isNotEmpty() }.distinct()

        /** Six decimals, computed the same way in Python, JS and Kotlin. */
        private fun rounded(value: Double) = floor(value * 1_000_000.0 + 0.5) / 1_000_000.0

        private fun top(items: List<Pair<String, Double>>, limit: Int): List<ContextTerm> =
            items.sortedWith(compareByDescending<Pair<String, Double>> { it.second }.thenBy { it.first }).take(limit).map { ContextTerm(it.first, rounded(it.second)) }

        private fun cosine(a: Map<String, Double>, b: Map<String, Double>, norm: Double): Double {
            val (small, large) = if (a.size > b.size) b to a else a to b
            val dot = small.entries.sumOf { it.value * (large[it.key] ?: 0.0) }
            return if (norm == 0.0) 0.0 else dot / norm
        }
    }
}

/** Just enough JSON for `vectors.jsonl` lines: one object of strings, numbers, nested objects, arrays, booleans and null. */
internal object MiniJson {
    fun parseObject(text: String): Map<String, Any?> {
        val reader = Reader(text)
        reader.skipSpace()
        val value = reader.value()
        reader.skipSpace()
        require(reader.atEnd()) { "trailing text after JSON value: ${text.take(60)}" }
        @Suppress("UNCHECKED_CAST")
        return value as? Map<String, Any?> ?: throw IllegalArgumentException("not a JSON object: ${text.take(60)}")
    }

    private class Reader(val text: String) {
        var i = 0
        fun atEnd() = i >= text.length
        fun skipSpace() { while (i < text.length && text[i].isWhitespace()) i++ }
        fun expect(c: Char) { require(i < text.length && text[i] == c) { "expected '$c' at $i" }; i++ }

        fun value(): Any? {
            skipSpace()
            require(i < text.length) { "unexpected end of JSON" }
            return when (val c = text[i]) {
                '{' -> obj()
                '[' -> array()
                '"' -> string()
                't' -> literal("true", true)
                'f' -> literal("false", false)
                'n' -> literal("null", null)
                else -> if (c == '-' || c.isDigit()) number() else throw IllegalArgumentException("unexpected '$c' at $i")
            }
        }

        fun literal(word: String, result: Any?): Any? {
            require(text.startsWith(word, i)) { "bad literal at $i" }
            i += word.length
            return result
        }

        fun number(): Double {
            val start = i
            while (i < text.length && (text[i].isDigit() || text[i] in "+-.eE")) i++
            return text.substring(start, i).toDoubleOrNull() ?: throw IllegalArgumentException("bad number at $start")
        }

        fun string(): String {
            expect('"')
            val out = StringBuilder()
            while (true) {
                require(i < text.length) { "unterminated string" }
                val c = text[i++]
                when (c) {
                    '"' -> return out.toString()
                    '\\' -> {
                        require(i < text.length) { "unterminated escape" }
                        when (val e = text[i++]) {
                            '"', '\\', '/' -> out.append(e)
                            'b' -> out.append('\b')
                            'f' -> out.append('\u000C')
                            'n' -> out.append('\n')
                            'r' -> out.append('\r')
                            't' -> out.append('\t')
                            'u' -> {
                                require(i + 4 <= text.length) { "short \\u escape" }
                                out.append(text.substring(i, i + 4).toInt(16).toChar()); i += 4
                            }
                            else -> throw IllegalArgumentException("bad escape \\$e")
                        }
                    }
                    else -> out.append(c)
                }
            }
        }

        fun obj(): Map<String, Any?> {
            expect('{')
            val out = LinkedHashMap<String, Any?>()
            skipSpace()
            if (text.getOrNull(i) == '}') { i++; return out }
            while (true) {
                skipSpace()
                val key = string()
                skipSpace(); expect(':')
                out[key] = value()
                skipSpace()
                when (text.getOrNull(i++)) {
                    ',' -> continue
                    '}' -> return out
                    else -> throw IllegalArgumentException("expected ',' or '}' at ${i - 1}")
                }
            }
        }

        fun array(): List<Any?> {
            expect('[')
            val out = mutableListOf<Any?>()
            skipSpace()
            if (text.getOrNull(i) == ']') { i++; return out }
            while (true) {
                out.add(value())
                skipSpace()
                when (text.getOrNull(i++)) {
                    ',' -> continue
                    ']' -> return out
                    else -> throw IllegalArgumentException("expected ',' or ']' at ${i - 1}")
                }
            }
        }
    }
}
