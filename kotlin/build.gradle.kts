import org.jetbrains.kotlin.gradle.ExperimentalWasmDsl

plugins {
    kotlin("multiplatform") version "2.1.21"
    `maven-publish`
}

group = "com.hereliesaz"
version = "0.1.0"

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
        commonTest.dependencies { implementation(kotlin("test")) }
    }
}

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
