# VlessForU Mod — isolated workspace

This branch is the clean workspace for the VlessForU-based experiment. It starts from `master`, not from the archived ProBel/AWG work.

## APK analysis

The public VlessForU repository publishes release APKs but does not provide the Android Gradle/Kotlin source project. The workflow downloads the pinned v2.1.1 APK, verifies its SHA-256, runs JADX and Apktool, and uploads the analysis reports as a GitHub Actions artifact.

Decompiled output is not committed to this repository. It is an inspection aid, not a guaranteed buildable reconstruction of the original project.

## Next step

Inspect the generated report, identify the application architecture and embedded VPN engine, then build a separate, maintainable Android project for VlessForU Mod. Keep this branch independent of the archived ProBel implementation.
