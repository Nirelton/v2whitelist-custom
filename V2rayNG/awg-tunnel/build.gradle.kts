@file:Suppress("UnstableApiUsage")

import org.gradle.api.tasks.testing.logging.TestLogEvent

plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "com.kiktor.v2whitelist.tunnel"
    compileSdk = 36

    defaultConfig {
        minSdk = 24
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    externalNativeBuild {
        cmake {
            path = file("../awg-android/tunnel/tools/CMakeLists.txt")
        }
    }

    sourceSets {
        getByName("main") {
            java.srcDir("../awg-android/tunnel/src/main/java")
            manifest.srcFile("../awg-android/tunnel/src/main/AndroidManifest.xml")
        }
    }

    flavorDimensions += "distribution"
    productFlavors {
        create("playstore") {
            dimension = "distribution"
            externalNativeBuild {
                cmake {
                    arguments("-DANDROID_PACKAGE_NAME=com.kiktor.v2whitelist")
                }
            }
        }
        create("fdroid") {
            dimension = "distribution"
            externalNativeBuild {
                cmake {
                    arguments("-DANDROID_PACKAGE_NAME=com.kiktor.v2whitelist.fdroid")
                }
            }
        }
    }

    buildTypes {
        all {
            externalNativeBuild {
                cmake {
                    targets("libwg-go.so", "libwg.so", "libwg-quick.so")
                    arguments("-DGRADLE_USER_HOME=${project.gradle.gradleUserHomeDir}")
                }
            }
        }
    }

    testOptions.unitTests.all {
        it.testLogging {
            events(TestLogEvent.PASSED, TestLogEvent.SKIPPED, TestLogEvent.FAILED)
        }
    }

    lint {
        disable += "LongLogTag"
        disable += "NewApi"
    }
}

dependencies {
    implementation(libs.androidx.annotation)
    implementation(libs.androidx.collection)
    compileOnly(libs.jsr305)
    testImplementation(libs.junit)
}
