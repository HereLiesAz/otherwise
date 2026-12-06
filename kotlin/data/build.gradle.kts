plugins {
    kotlin("jvm")
    `maven-publish`
}

group = "com.hereliesaz"
version = "0.2.1"

// The repository's data/ directory ships as classpath resources, SWOW and idioms included. See ../../NOTICE.md for terms.
// The licence texts travel with the jar.
sourceSets.main {
    resources.srcDir("../../data")
    resources.srcDir("../../LICENSES")
}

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
