package com.hereliesaz.otherwise

/** One line an app stores or exchanges for a chosen pair: [PairRecord] (`anchor × remote via hub; hub`) or [NoPair]
 * (`none: reason`, for when no coherent pair was found). [format] and [PairRecord.parse] are inverses, so an app
 * never writes its own pattern for this line.
 */
sealed interface PairLine {
    /** The canonical single-line text. */
    fun format(): String

    companion object {
        /** The record or no-pair line [text] spells, or null when it is neither (blank, wrong shape, or a name that breaks the format). */
        fun parse(text: String): PairLine? = NoPair.parse(text) ?: PairRecord.parse(text)
    }
}

/** An anchor, a remote concept and the mechanisms (hubs) they share, in the canonical text form
 * `anchor × remote via hub1; hub2` (`anchor × remote` when no mechanism is established).
 *
 * Names are the concepts' ids. They must be non-blank, trimmed, single-line and must not contain ` × ` or ` via ` (or end with ` ×` or ` via`) or,
 * for a hub, `;`, because those would make the line ambiguous; the constructor rejects such a name instead of writing a line
 * that parses back to something else.
 */
data class PairRecord(val anchor: String, val remote: String, val bridges: List<String> = emptyList()) : PairLine {
    init {
        requireName(anchor, "anchor")
        require(!anchor.startsWith("none:")) { "anchor \"$anchor\" starts with \"none:\", which marks a NoPair line" }
        requireName(remote, "remote")
        bridges.forEach {
            requireName(it, "hub")
            require(';' !in it) { "hub \"$it\" contains ';'" }
        }
    }

    override fun format(): String =
        "$anchor $TIMES $remote" + if (bridges.isEmpty()) "" else " $VIA " + bridges.joinToString("; ")

    /** The pair as a gap with no evidence: novelty and co-occurrence 0, distance unknown, domains unknown (`crossDomain` true as in the
     * other record-to-gap conversions). Enough for [synthesisPrompt]; rank a graph with [rankCandidates] for real evidence.
     */
    fun toGap(): StructuralGap =
        StructuralGap(ConceptNode(anchor), ConceptNode(remote), 0.0, 0.0, bridges, null, true)

    companion object {
        internal const val TIMES = "×"
        internal const val VIA = "via"

        private fun requireName(name: String, what: String) {
            require(name.isNotBlank() && name == name.trim()) { "$what \"$name\" is blank or has surrounding space" }
            require('\n' !in name && '\r' !in name) { "$what \"$name\" spans lines" }
            require(" $TIMES " !in name && " $VIA " !in name && !name.endsWith(" $TIMES") && !name.endsWith(" $VIA")) {
                "$what \"$name\" contains or ends with \" $TIMES\" or \" $VIA\""
            }
        }

        /** The record [text] spells, or null when it is not one (including the `none:` form, which is a [NoPair]). */
        fun parse(text: String): PairRecord? {
            val line = text.trim()
            val split = line.indexOf(" $TIMES ")
            if (split <= 0) return null
            val anchor = line.substring(0, split)
            val rest = line.substring(split + 3)
            val viaAt = rest.indexOf(" $VIA ")
            val remote = if (viaAt < 0) rest else rest.substring(0, viaAt)
            val hubs = if (viaAt < 0) emptyList() else rest.substring(viaAt + 5).split(';').map { it.trim() }
            if (hubs.any { it.isEmpty() }) return null
            return try { PairRecord(anchor, remote, hubs) } catch (_: IllegalArgumentException) { null }
        }
    }
}

/** The line for "no coherent pair": `none: reason`. */
data class NoPair(val reason: String) : PairLine {
    init {
        require(reason.isNotBlank() && reason == reason.trim() && '\n' !in reason && '\r' !in reason) { "reason is blank, padded or spans lines" }
    }

    override fun format(): String = "none: $reason"

    companion object {
        /** The no-pair line [text] spells, or null. The prefix is `none:` in lower case, as [format] writes it. */
        fun parse(text: String): NoPair? {
            val line = text.trim()
            if (!line.startsWith("none:")) return null
            val reason = line.substring(5).trim()
            return try { NoPair(reason) } catch (_: IllegalArgumentException) { null }
        }
    }
}

/** The record for this gap: its two concept ids and its shared mechanisms. Evidence (novelty, distance) is not part of the line. */
fun StructuralGap.toPairRecord(): PairRecord = PairRecord(nodeA.id, nodeB.id, sharedBridges)
