package com.hereliesaz.otherwise

/** What [rankCandidates] ranks and how.
 * [anchors]: ids to rank from; when null, every node that is not a MECHANISM_BRIDGE (and has [anchorRole] when that is set).
 * [targetRole]: restricts the remote side, as in [BisociativeGraph.findStructuralGaps].
 * [maxUse]: pairs used more often than this are dropped; the default keeps every pair, because a used pair is penalized by
 * novelty and ordered last among equals, not forbidden.
 * [remotenessWeight]: as in [BisociativeGraph.findStructuralGaps]; it only has an effect where the caller recorded costs with
 * [BisociativeGraph.setAssociativeCost].
 */
data class CandidateOptions(
    val anchors: List<String>? = null,
    val anchorRole: NodeRole? = null,
    val targetRole: NodeRole? = null,
    val topK: Int = 10,
    val maxUse: Double = Double.POSITIVE_INFINITY,
    val requireBridge: Boolean = true,
    val requireCrossDomain: Boolean = true,
    val remotenessWeight: Double = 0.0
)

/** Ranked candidate pairs from any graph in one call, least-used first.
 *
 * Use is the pair's observed co-occurrence weight: a caller records a pair it has used with [BisociativeGraph.addEdge], and a pair
 * never used has weight 0. Order: fewer uses first, then higher novelty, then ids, so equal evidence ranks the same way on every run
 * and the result is the least-used tier an app picks from, not a single forced winner. A pair reachable from both ends appears once.
 * Say which end is the anchor with [CandidateOptions.anchors] or [CandidateOptions.anchorRole]; with neither, every non-mechanism node is
 * an anchor, the pair is unordered, and it is listed with the smaller id first.
 * Communities are computed once for the call, not once per anchor.
 *
 * Requires nothing beyond the graph: concept rows, an app's own memory and ingested text all rank the same way. Without typed
 * mechanisms and with `requireBridge = false` the ranking falls back to community and distance evidence, which is exploratory.
 */
fun BisociativeGraph.rankCandidates(options: CandidateOptions = CandidateOptions()): List<StructuralGap> {
    require(options.topK >= 0 && options.maxUse >= 0 && !options.maxUse.isNaN())
    val known = concepts().associateBy { it.id }
    val anchors = (options.anchors?.filter { it in known }?.distinct()
        ?: known.values.filter { it.role != NodeRole.MECHANISM_BRIDGE && (options.anchorRole == null || it.role == options.anchorRole) }.map { it.id })
        .sorted()
    if (anchors.isEmpty() || options.topK == 0) return emptyList()
    val communities = detectCommunities()
    val ordered = compareBy<StructuralGap> { it.observedCooccurrence }.thenByDescending { it.noveltyScore }
        .thenBy { it.nodeA.id }.thenBy { it.nodeB.id }
    val best = LinkedHashMap<Pair<String, String>, StructuralGap>()
    for (anchor in anchors) {
        val gaps = gapsFrom(anchor, options.targetRole, Int.MAX_VALUE, options.maxUse, options.requireBridge,
            options.requireCrossDomain, options.remotenessWeight, communities)
        for (gap in gaps) {
            val a = gap.nodeA.id
            val b = gap.nodeB.id
            val key = if (a <= b) a to b else b to a
            val kept = best[key]
            if (kept == null || ordered.compare(gap, kept) < 0) best[key] = gap
        }
    }
    val unordered = options.anchors == null && options.anchorRole == null
    // Each direction can score differently (remoteness is scaled per source); the better one wins, listed smaller id first.
    return best.values.map { if (unordered && it.nodeA.id > it.nodeB.id) it.copy(nodeA = it.nodeB, nodeB = it.nodeA) else it }
        .sortedWith(ordered).take(options.topK)
}
