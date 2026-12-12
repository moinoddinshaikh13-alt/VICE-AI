pluginManagement {
    repositories {
        google()
        // Android Gradle Plugin transitive dependencies can be served by
        // Google's Maven Central mirror when Maven Central rate-limits CI.
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        // Google-hosted Maven Central mirror provides a fallback when
        // repo.maven.apache.org rate-limits hosted CI runners (HTTP 429).
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
    }
}
rootProject.name = "ViceAndroid"
include(":app")
