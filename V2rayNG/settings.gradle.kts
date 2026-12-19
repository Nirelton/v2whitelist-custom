pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        maven { url = uri("https://maven-central.storage-download.googleapis.com/maven2/") }
        mavenCentral()
        maven { url = uri("https://jitpack.io") }
    }
}
plugins {
    id("com.android.settings") version "9.0.0"
}
@Suppress("UnstableApiUsage")
configure<com.android.build.api.dsl.SettingsExtension> {
    buildToolsVersion = "36.0.0"
    compileSdk = 36
    minSdk = 24
    ndkVersion = "26.1.10909125"
}
rootProject.name = "v2rayNG"
include(":app")
include(":core:model")
include(":core:config")
include(":core:subscription")
include(":core:domain")
include(":core:repository")
include(":desktopApp")
include(":awg-tunnel")
project(":awg-tunnel").projectDir = file("awg-android/tunnel")
