pluginManagement { repositories { gradlePluginPortal(); mavenCentral() } }
dependencyResolutionManagement { repositories { mavenCentral() } }
rootProject.name = "otherwise"
include(":otherwise-data")
project(":otherwise-data").projectDir = file("data")
