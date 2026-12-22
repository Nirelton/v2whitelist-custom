# VlessForU APK analysis

This directory is an isolated research workspace for the Android client distributed in [bobrinaw/vlessforu release Client](https://github.com/bobrinaw/vlessforu/releases/tag/Client).

## Scope

- Download the published APK without modifying or redistributing it in the source tree.
- Verify its SHA-256 digest.
- Produce JADX Java/Kotlin-like decompilation and Apktool resource/manifest output as CI artifacts.
- Inspect package identity, components, permissions, native libraries, embedded engines and dependencies.
- Use the findings to decide which features can be implemented cleanly in this repository.

## Important distinction

The public VlessForU repository currently contains its subscription-collection Python project and release binaries; it does not publish the Android app's Gradle/Kotlin source project. APK decompilation is therefore an analysis aid, not a guaranteed reconstruction of the original buildable project. Decompiled output stays in workflow artifacts and is not committed here.

## Run

Open Actions → VlessForU APK analysis → Run workflow. The workflow downloads the pinned v2.1.1.apk, checks its expected SHA-256, runs JADX and Apktool, and uploads the reports.

## Next engineering step

After inspecting the report, implement only the relevant, independently understood behaviours in the existing Android project. Preserve attribution and comply with the applicable licences and the original project's terms. Do not copy opaque or obfuscated implementation wholesale.
