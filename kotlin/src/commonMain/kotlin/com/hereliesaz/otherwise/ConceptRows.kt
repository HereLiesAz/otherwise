package com.hereliesaz.otherwise

/** Parser and validator for concept row files (`id<TAB>ROLE<TAB>domain<TAB>bridge1|bridge2`).
 * One implementation serves the app, the tests and the otherwise skill; errors name the row.
 */
object ConceptRows {
    private val roles = NodeRole.entries.filter { it != NodeRole.RHETORICAL_DEVICE && it != NodeRole.CONCEPT }.map { it.name }.toSet()

    /** Return the rows of [text]. Blank lines and lines starting with `#` are skipped.
     * Throws [IllegalArgumentException] naming the line for a wrong field count, an unknown role,
     * a duplicate id or a bridge that is not declared as its own MECHANISM_BRIDGE row.
     */
    fun parse(text: String): List<String> {
        val rows = mutableListOf<String>()
        val ids = mutableSetOf<String>()
        val bridges = mutableSetOf<String>()
        val references = mutableListOf<Triple<Int, String, String>>()
        text.lines().forEachIndexed { index, line ->
            if (line.isBlank() || line.startsWith("#")) return@forEachIndexed
            val fields = line.split('\t')
            val where = "line ${index + 1}"
            require(fields.size == 4) { "$where: need 4 tab-separated fields id, ROLE, domain, bridges; got ${fields.size}" }
            require(fields[0].isNotBlank()) { "$where: blank id" }
            require(fields[1] in roles) { "$where (${fields[0]}): role must be one of ${roles.sorted().joinToString(", ")}; got \"${fields[1]}\"" }
            require(ids.add(fields[0])) { "$where: duplicate id \"${fields[0]}\"" }
            if (fields[1] == NodeRole.MECHANISM_BRIDGE.name) bridges.add(fields[0])
            fields[3].split('|').filter { it.isNotEmpty() }.forEach {
                require(it != fields[0]) { "$where (${fields[0]}): bridge \"$it\" references itself" }
                references.add(Triple(index + 1, fields[0], it))
            }
            rows.add(line)
        }
        for ((line, id, bridge) in references) require(bridge in bridges) { "line $line ($id): bridge \"$bridge\" has no MECHANISM_BRIDGE row" }
        return rows
    }
}
