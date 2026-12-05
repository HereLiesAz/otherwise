package com.hereliesaz.otherwise.data

/**
 * Bundled datasets, read from the classpath. Paths are relative to the repository's `data/` directory,
 * for example `swow/edges.tsv` or `idioms/idioms.tsv`.
 */
object OtherwiseData {
    fun text(path: String): String =
        (OtherwiseData::class.java.classLoader.getResourceAsStream(path)
            ?: error("otherwise-data does not contain $path"))
            .use { it.readBytes().toString(Charsets.UTF_8) }

    fun lines(path: String): List<String> = text(path).lines().filter { it.isNotEmpty() }
}
