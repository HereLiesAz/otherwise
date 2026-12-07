package com.hereliesaz.otherwise

import kotlin.math.exp
import kotlin.math.ln
import kotlin.math.roundToInt

/** A task-local, replayable intent graph. Options and comparisons are immutable caller-owned
 * observations; the engine never interprets prose, invents a preference or replaces a baseline.
 * See docs/INTENT-DISCOVERY.md for the version-one row contract and decision policy.
 */
object Intent {
    private data class PairKey(val axis: String, val low: String, val high: String, val background: String)
    private data class Contrast(val id: String, val left: String, val right: String, val key: PairKey?)
    private data class Exposure(val key: PairKey?, val epoch: Int, var vote: String = "PENDING")
    private data class Count(var low: Int = 0, var high: Int = 0)
    private data class Question(val contrast: Contrast, val score: Int, val count: Int)

    private fun fields(row: String, n: Int): List<String> = row.split('\t').also {
        require(it.size == n && it.none { f -> '\n' in f || '\r' in f }) { "Invalid intent row: $row" }
    }
    private fun token(s: String): String = s.also {
        require(it.isNotEmpty() && it.all { c -> c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-" }) { "Invalid intent identifier: $s" }
    }
    private fun entropy(p: Double): Double = if (p <= 0 || p >= 1) 0.0 else
        -(p * ln(p) + (1 - p) * ln(1 - p)) / ln(2.0)

    /** Expected information (millionths of a bit) for a binary preference hypothesis with a
     * symmetric 3:1 likelihood ratio per directional response. A planning heuristic, not a
     * calibrated probability of user intent; non-directional responses do not update it.
     */
    private fun information(c: Count): Int {
        val p = 1.0 / (1.0 + exp(-(c.low - c.high).toDouble() * ln(3.0)))
        return ((entropy(0.25 + 0.5 * p) - entropy(0.25)).coerceAtLeast(0.0) * 1_000_000).roundToInt()
    }

    /** Replay one task and return deterministic STATE, AXIS, EVIDENCE, OUTCOME and NEXT rows.
     * Only caller-confirmed, single-axis comparisons with fully specified matching backgrounds
     * contribute directional evidence. Reopening an axis starts a new epoch; old outcomes remain.
     * No inferred preference is an instruction. Only explicit ACCEPT replaces the baseline.
     */
    fun plan(axes: List<String>, options: List<String>, comparisons: List<String>, events: List<String>): List<String> {
        val dimensions = sortedMap(axes.map { row ->
            val (id, raw) = fields(row, 2)
            val values = raw.split('|').map(::token)
            require(values.size >= 2 && values.distinct().size == values.size) { "Invalid axis: $id" }
            token(id) to values.toSet()
        })
        require(dimensions.isNotEmpty()) { "No intent axes" }
        val alternatives = sortedMap(options.map { row ->
            val (id, raw) = fields(row, 2)
            val values = sortedMap(if (raw.isEmpty()) emptyList() else raw.split('|').map {
                val f = it.split('='); require(f.size == 2 && f[1] in dimensions[f[0]].orEmpty()) { "Invalid option value: $it" }
                f[0] to f[1]
            })
            token(id) to values
        })
        fun background(values: Map<String, String>, axis: String) = values.entries.filter { it.key != axis }
            .sortedBy { it.key }.joinToString("|") { "${it.key}=${it.value}" }
        val seenPairs = mutableSetOf<Pair<String, String>>()
        val contrasts = sortedMap(comparisons.map { row ->
            val (id, left, right, verified) = fields(row, 4)
            val a = alternatives[left] ?: throw IllegalArgumentException("Unknown option: $left")
            val b = alternatives[right] ?: throw IllegalArgumentException("Unknown option: $right")
            require(left != right && seenPairs.add(if (left < right) left to right else right to left)) { "Duplicate comparison: $id" }
            require(verified in listOf("yes", "no")) { "Invalid verification: $id" }
            val changed = dimensions.keys.filter { a[it] != b[it] }
            val axis = changed.singleOrNull()
            val key = if (verified == "yes" && axis != null && a.keys == dimensions.keys && b.keys == dimensions.keys) {
                val values = listOf(a.getValue(axis), b.getValue(axis)).sorted()
                PairKey(axis, values[0], values[1], background(a, axis))
            } else null
            token(id) to Contrast(id, left, right, key)
        })
        val required = mutableMapOf<String, String>()
        val delegated = mutableSetOf<String>()
        val epochs = dimensions.keys.associateWith { 0 }.toMutableMap()
        val shown = mutableMapOf<String, Exposure>()
        val eventIds = mutableSetOf<String>()
        var baseline: String? = null
        var requested = true
        fun feasible(option: String) = required.all { (k, v) -> alternatives.getValue(option)[k] == v }
        fun eligible(c: Contrast): Boolean {
            val key = c.key ?: return false
            if (key.axis in required || key.axis in delegated || !feasible(c.left) || !feasible(c.right)) return false
            val base = baseline?.let { alternatives.getValue(it) } ?: return true
            return base.keys.containsAll(dimensions.keys - key.axis) && background(base, key.axis) == key.background
        }
        for (row in events) {
            val (id, kind, target, value) = fields(row, 4)
            require(eventIds.add(token(id))) { "Duplicate intent event: $id" }
            when (kind) {
                "REQUIRE", "DELEGATE", "REOPEN" -> {
                    require(target in dimensions) { "Unknown axis: $target" }
                    if (kind == "REQUIRE") require(value in dimensions.getValue(target)) { "Invalid required value: $target" }
                    else require(value.isEmpty()) { "Unexpected value: $id" }
                    val changed = when (kind) {
                        "REQUIRE" -> required[target] != value || target in delegated
                        "DELEGATE" -> target !in delegated
                        else -> true
                    }
                    if (changed) epochs[target] = epochs.getValue(target) + 1
                    required.remove(target); delegated.remove(target)
                    if (kind == "REQUIRE") required[target] = value
                    if (kind == "DELEGATE") delegated.add(target)
                    if (changed) requested = true
                }
                "BASELINE", "ACCEPT" -> {
                    require(value.isEmpty() && target in alternatives) { "Invalid baseline: $id" }
                    require(kind != "BASELINE" || baseline == null) { "Baseline already set; use ACCEPT" }
                    require(kind != "ACCEPT" || feasible(target)) { "Acceptance violates a requirement: $target" }
                    baseline = target; requested = false
                }
                "DISSATISFIED", "EXPLORE" -> {
                    require(value.isEmpty() && target == (baseline ?: "")) { "Feedback must name current baseline: $id" }
                    requested = true
                }
                "SHOW" -> {
                    val c = contrasts[target] ?: throw IllegalArgumentException("Unknown comparison: $target")
                    require(value.isEmpty() && target !in shown) { "Comparison already shown or invalid: $id" }
                    val key = c.key?.takeIf { eligible(c) }
                    shown[target] = Exposure(key, key?.let { epochs.getValue(it.axis) } ?: -1)
                }
                "VOTE" -> {
                    val exposure = shown[target] ?: throw IllegalArgumentException("Comparison not shown: $target")
                    require(value in listOf("A", "B", "TIE", "NEITHER", "UNSURE", "WITHDRAW")) { "Invalid vote: $id" }
                    exposure.vote = value
                }
                else -> throw IllegalArgumentException("Unknown intent event: $kind")
            }
        }
        val evidence = mutableMapOf<PairKey, Count>()
        for ((id, exposure) in shown) {
            val key = exposure.key ?: continue
            if (exposure.epoch != epochs.getValue(key.axis) || exposure.vote !in listOf("A", "B")) continue
            val c = contrasts.getValue(id)
            val winner = if (exposure.vote == "A") c.left else c.right
            val count = evidence.getOrPut(key) { Count() }
            if (alternatives.getValue(winner).getValue(key.axis) == key.low) count.low++ else count.high++
        }
        val questions = contrasts.values.filter { it.id !in shown && eligible(it) }.map { c ->
            val count = evidence[c.key] ?: Count()
            Question(c, information(count), count.low + count.high)
        }.sortedWith(compareByDescending<Question> { it.score }.thenBy { it.count }.thenBy { it.contrast.id })
        val mismatches = required.keys.filter { baseline == null || alternatives.getValue(baseline)[it] != required[it] }.sorted()
        val action = when {
            mismatches.isNotEmpty() -> "REFINE"
            !requested -> "HOLD"
            questions.isNotEmpty() -> "EXPLORE"
            delegated.isNotEmpty() -> "DELEGATE"
            else -> "ASK"
        }
        val out = mutableListOf(listOf("STATE", baseline.orEmpty(), if (requested) "open" else "closed", action, mismatches.joinToString("|")).joinToString("\t"))
        for (axis in dimensions.keys) out.add(listOf("AXIS", axis, when (axis) {
            in required -> "REQUIRED"; in delegated -> "DELEGATED"; else -> "UNKNOWN"
        }, required[axis].orEmpty(), epochs.getValue(axis).toString()).joinToString("\t"))
        for ((key, count) in evidence.entries.sortedWith(compareBy({ it.key.axis }, { it.key.low }, { it.key.high }, { it.key.background }))) {
            out.add(listOf("EVIDENCE", key.axis, key.low, key.high, key.background, count.low.toString(), count.high.toString()).joinToString("\t"))
        }
        for ((id, e) in shown.entries.sortedBy { it.key }) out.add(listOf("OUTCOME", id, e.vote, when {
            e.key == null -> "UNATTRIBUTED"
            e.epoch != epochs.getValue(e.key.axis) -> "HISTORICAL"
            else -> "CURRENT"
        }).joinToString("\t"))
        if (action == "EXPLORE") for (q in questions) out.add(listOf("NEXT", q.contrast.id, q.contrast.key!!.axis,
            q.score.toString(), q.count.toString()).joinToString("\t"))
        return out
    }

    /** Common Kotlin has no sortedMapOf; preserve deterministic order and reject duplicate keys. */
    private fun <V> sortedMap(entries: List<Pair<String, V>>): Map<String, V> {
        require(entries.map { it.first }.distinct().size == entries.size) { "Duplicate intent identifier" }
        return entries.sortedBy { it.first }.toMap()
    }
}
