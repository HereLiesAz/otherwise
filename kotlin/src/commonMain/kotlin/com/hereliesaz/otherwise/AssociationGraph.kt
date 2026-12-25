package com.hereliesaz.otherwise

import kotlin.math.ln
import kotlin.math.sqrt

/** Cheapest association chain between two words: [cost] is the sum of -ln(strength) along [chain]. */
data class AssociationPath(val hops: Int, val cost: Double, val chain: List<String>)

/** Word-association graph (cue, response, strength rows such as the bundled SWOW-EN18 edges).
 *
 * Associations count both ways when searching: the strongest stored direction between two words is
 * the edge strength. A higher path cost means a more remote pair. "No path" means no path through
 * the stored edges (only the strongest responses per cue are kept), not that none exists in the
 * full data. Remoteness here is lay word association; it is evidence, never proof of a valid analogy.
 */
class AssociationGraph private constructor(
    private val undirected: Map<String, Map<String, Double>>,
    private val responses: Map<String, Map<String, Double>>
) {
    val size: Int get() = undirected.size

    operator fun contains(word: String) = word.lowercase() in undirected

    /** Strongest associates of [word], strongest first. */
    fun near(word: String, count: Int = 15): List<Pair<String, Double>> =
        undirected[word.lowercase()].orEmpty().entries.sortedWith(compareByDescending<Map.Entry<String, Double>> { it.value }.thenBy { it.key })
            .take(count).map { it.key to it.value }

    /** Cheapest cost from [source] to every reachable word (one Dijkstra run). */
    fun costsFrom(source: String): Map<String, Double> = search(source.lowercase(), null).first

    /** Cheapest chain between two words, or null when either is unknown or unreachable. */
    fun path(from: String, to: String): AssociationPath? {
        val x = from.lowercase(); val y = to.lowercase()
        if (x !in undirected || y !in undirected) return null
        val (dist, prev) = search(x, y)
        val cost = dist[y] ?: return null
        val chain = mutableListOf(y)
        while (chain.first() != x) chain.add(0, prev.getValue(chain.first()))
        return AssociationPath(chain.size - 1, cost, chain)
    }

    /** Direct strength of [cue] giving [response], or 0. */
    fun direct(cue: String, response: String): Double = responses[cue.lowercase()]?.get(response.lowercase()) ?: 0.0

    /** Cosine of the two words' response vectors, or null when either is not a cue here. */
    fun responseCosine(a: String, b: String): Double? {
        val va = responses[a.lowercase()] ?: return null
        val vb = responses[b.lowercase()] ?: return null
        var dot = 0.0; var na = 0.0; var nb = 0.0
        for ((k, x) in va) { na += x * x; vb[k]?.let { dot += x * it } }
        for (x in vb.values) nb += x * x
        return if (na == 0.0 || nb == 0.0) null else dot / sqrt(na * nb)
    }

    private fun search(source: String, target: String?): Pair<Map<String, Double>, Map<String, String>> {
        val dist = hashMapOf<String, Double>()
        val prev = hashMapOf<String, String>()
        if (source !in undirected) return dist to prev
        dist[source] = 0.0
        val heap = MinHeap()
        heap.push(0.0, source)
        while (heap.isNotEmpty()) {
            val (d, u) = heap.pop()
            if (d > (dist[u] ?: Double.POSITIVE_INFINITY)) continue
            if (u == target) break
            for ((v, w) in undirected.getValue(u)) {
                val next = d - ln(w)
                if (next < (dist[v] ?: Double.POSITIVE_INFINITY)) { dist[v] = next; prev[v] = u; heap.push(next, v) }
            }
        }
        return dist to prev
    }

    private class MinHeap {
        private val costs = ArrayList<Double>()
        private val words = ArrayList<String>()
        fun isNotEmpty() = costs.isNotEmpty()
        fun push(cost: Double, word: String) {
            costs.add(cost); words.add(word)
            var i = costs.size - 1
            while (i > 0) {
                val p = (i - 1) / 2
                if (costs[p] <= costs[i]) break
                swap(p, i); i = p
            }
        }
        fun pop(): Pair<Double, String> {
            val top = costs[0] to words[0]
            val last = costs.size - 1
            costs[0] = costs[last]; words[0] = words[last]
            costs.removeAt(last); words.removeAt(last)
            var i = 0
            while (true) {
                var s = i
                for (c in intArrayOf(2 * i + 1, 2 * i + 2)) if (c < costs.size && costs[c] < costs[s]) s = c
                if (s == i) break
                swap(s, i); i = s
            }
            return top
        }
        private fun swap(a: Int, b: Int) {
            val c = costs[a]; costs[a] = costs[b]; costs[b] = c
            val w = words[a]; words[a] = words[b]; words[b] = w
        }
    }

    companion object {
        /** Parse `cue<TAB>response<TAB>strength[<TAB>...]` rows. A header row (non-numeric strength) is skipped. */
        fun parse(edgesTsv: String): AssociationGraph {
            val undirected = hashMapOf<String, HashMap<String, Double>>()
            val responses = hashMapOf<String, HashMap<String, Double>>()
            fun add(u: String, v: String, w: Double) {
                val m = undirected.getOrPut(u) { hashMapOf() }
                m[v] = maxOf(m[v] ?: 0.0, w)
            }
            for (line in edgesTsv.lineSequence()) {
                if (line.isEmpty() || line.startsWith("#")) continue
                val f = line.split('\t')
                if (f.size < 3) continue
                val w = f[2].toDoubleOrNull() ?: continue
                if (!w.isFinite() || w <= 0.0 || w > 1.0) continue // strengths are probabilities; w > 1 would make -ln(w) negative and loop Dijkstra
                add(f[0], f[1], w); add(f[1], f[0], w)
                responses.getOrPut(f[0]) { hashMapOf() }[f[1]] = w
            }
            require(undirected.isNotEmpty()) { "No association edges found" }
            return AssociationGraph(undirected, responses)
        }
    }
}

/** Cheapest association cost for every (tension, vehicle) pair whose concepts are both in the graph.
 * A concept with no entry in [words] is looked up by its id.
 * [rows] are concept rows (`id<TAB>ROLE<TAB>domain<TAB>bridges`); [words] is `id<TAB>word` text.
 * Returns `anchor<TAB>remote<TAB>cost` lines; pairs with a word not in the graph, or no path, are omitted (unknown, not zero).
 */
fun associationCosts(graph: AssociationGraph, words: String, rows: List<String>): List<String> {
    val cue = words.lines().filter { it.isNotBlank() && !it.startsWith("#") }.map { it.split('\t') }
        .filter { it.size >= 2 }.associate { it[0] to it[1].lowercase() }
    val parsed = rows.map { it.split('\t') }
    val vehicles = parsed.filter { it[1] == "DOMAIN_VEHICLE" }.map { it[0] }
    val out = mutableListOf<String>()
    for (anchor in parsed.filter { it[1] == "PROBLEM_TENSION" }.map { it[0] }) {
        val from = cue[anchor] ?: anchor.lowercase()
        if (from !in graph) continue
        val costs = graph.costsFrom(from)
        for (vehicle in vehicles) {
            val cost = costs[cue[vehicle] ?: vehicle.lowercase()] ?: continue
            out.add("$anchor\t$vehicle\t$cost")
        }
    }
    return out
}
