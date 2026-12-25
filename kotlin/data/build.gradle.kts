plugins {
    kotlin("jvm")
    `maven-publish`
}

group = "com.hereliesaz"
// The publish job may pass -PpublicationVersion; anything that is not a version number (a branch name) is ignored.
version = (findProperty("publicationVersion") as String?)?.takeIf { it.matches(Regex("""\d+\.\d+\.\d+([-+].*)?""")) } ?: "0.7.4"

// A release tag that disagrees with the version must not publish. The central run exposes the tag as TARGET_REF_NAME.
tasks.withType<PublishToMavenRepository>().configureEach {
    doFirst {
        val tag = System.getenv("TARGET_REF_NAME")
        check(System.getenv("TARGET_REF_TYPE") != "tag" || tag?.removePrefix("v") == project.version.toString()) {
            "tag $tag does not match version ${project.version}"
        }
    }
}

// The repository's data/ directory ships as classpath resources, SWOW and idioms included. See ../../NOTICE.md for terms.
// The licence texts travel with the jar.
sourceSets.main {
    resources.srcDir("../../data")
    resources.srcDir("../../LICENSES")
}
// NOTICE.md travels with the jar, as it does in every other distribution.
tasks.processResources { from("../../NOTICE.md") }

// Research evidence (term graphs and sparse vectors, no text) from every current run in research/corpora/derived.
// Runs named in derived-superseded.txt are left out, as in the npm and PyPI data packages. evidence/index.tsv lists each
// space (collection, field, record kind) because a classpath cannot be listed.
val corpora = file("../../research/corpora")
val evidenceDir = layout.buildDirectory.dir("generated/evidence")
val bundleEvidence = tasks.register("bundleEvidence") {
    val derived = File(corpora, "derived")
    val superseded = File(corpora, "derived-superseded.txt")
    inputs.dir(derived)
    inputs.file(superseded)
    outputs.dir(evidenceDir)
    doLast {
        val out = evidenceDir.get().asFile.resolve("evidence")
        out.deleteRecursively()
        out.mkdirs()
        val retired = superseded.readLines().map { it.trim() }.filter { it.isNotEmpty() && !it.startsWith("#") }.toSet()
        val index = StringBuilder()
        derived.listFiles { f -> f.isDirectory && f.name !in retired }!!.sortedBy { it.name }.forEach { run ->
            val kind = Regex("\"record_kind\"\\s*:\\s*\"([^\"]*)\"")
                .find(File(run, "graph-manifest.json").takeIf { it.isFile }?.readText().orEmpty())?.groupValues?.get(1) ?: "unknown"
            run.listFiles { f -> f.isDirectory && File(f, "nodes.tsv").isFile && File(f, "vectors.jsonl").isFile }!!
                .sortedBy { it.name }.forEach { field ->
                    val target = File(out, "${run.name}/${field.name}").apply { mkdirs() }
                    File(field, "nodes.tsv").copyTo(File(target, "nodes.tsv"))
                    File(field, "vectors.jsonl").copyTo(File(target, "vectors.jsonl"))
                    index.append("${run.name}\t${field.name}\t$kind\n")
                }
        }
        File(out, "index.tsv").writeText(index.toString())
    }
}
sourceSets.main { resources.srcDir(evidenceDir) }
tasks.processResources { dependsOn(bundleEvidence) }

publishing {
    publications { create<MavenPublication>("maven") { from(components["java"]) } }
    repositories {
        maven {
            name = "GitHubPackages"
            url = uri("https://maven.pkg.github.com/HereLiesAz/otherwise")
            this.credentials {
                username = System.getenv("GITHUB_ACTOR")
                password = System.getenv("GITHUB_TOKEN")
            }
        }
    }
}
