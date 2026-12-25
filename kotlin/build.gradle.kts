import org.jetbrains.kotlin.gradle.ExperimentalWasmDsl

plugins {
    kotlin("multiplatform") version "2.5.0"
    kotlin("jvm") version "2.5.0" apply false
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

kotlin {
    jvm()
    js(IR) {
        browser()
        nodejs()
        useEsModules()
        binaries.executable()
    }
    @OptIn(ExperimentalWasmDsl::class)
    wasmJs { browser() }
    sourceSets {
        // SWOW and idioms come with the engine on the JVM. JS and Wasm consumers get them from the npm data packages.
        jvmMain.dependencies { api(project(":otherwise-data")) }
        commonTest.dependencies { implementation(kotlin("test")) }
    }
}

// The bundled research evidence parses to roughly 0.6 GB if every space is touched; the default test heap is too small for that.
tasks.withType<Test>().configureEach { maxHeapSize = "2g" }

// No Maven Central. GitHub Packages is the registry; JitPack builds tags from source and ignores this block.
// Publishing happens only through the central workflow, which supplies GITHUB_ACTOR and GITHUB_TOKEN.
publishing {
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
