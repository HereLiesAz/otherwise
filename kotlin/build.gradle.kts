import org.jetbrains.kotlin.gradle.ExperimentalWasmDsl

plugins {
    kotlin("multiplatform") version "2.5.0"
    kotlin("jvm") version "2.5.0" apply false
    `maven-publish`
}

group = "com.hereliesaz"
version = "0.6.0"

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
