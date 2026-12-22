# VlessForU Android source hunt — audit log

Audit date: 2026-12-23

## Result

No publicly verifiable Android application source tree has been found yet. The official repository `bobrinaw/vlessforu` is a Python subscription collector/publisher, not the Android client project.

The public repository's default branch is `main`. Its complete recursive tree contains only:
- `1.py` — Python collector/checker/publisher;
- `README.md`;
- `color.txt`, `geoip.dat`, `geosite.dat`;
- `lol` — source-list file;
- `working_configs.txt`;
- two small auxiliary files.

It has one public branch (`main`) and no Gradle project, Android manifest, Kotlin/Java source tree, or Android build files in the checked tree.

## Related public repositories checked

The GitHub repository search for `vlessforu` returned:
- `bobrinaw/vlessforu` — official repository; Python only;
- `Kreonda/vlessforu` — mirror/fork-like copy; Python/site files only;
- `neochen0807/vlessforu` — mirror/fork-like copy; same Python collector files;
- `mahdijamali9262/vlessforu` — mirror/fork-like copy; same Python collector files;
- `vlessforu/vlessforu` — empty repository.

The owner's other public repository, `bobrinaw/bobrinaw.github.io`, contains only a static `index.html`, README and CNAME. It does not contain Android source.

A public APK catalogue reports the package identifier `com.vlessforu.vpn.debug` for version 2.0.1, but that is third-party metadata and must be confirmed against the official 2.1.1 APK manifest before use.

## Source/license ambiguity

One third-party app listing describes the Android client as open source. However:
- the official GitHub repo does not link an Android source repository;
- the official repo metadata reports no declared license;
- the app listing does not identify a source URL or license text.

Therefore the open-source claim is currently unverified. Do not assume permission to redistribute or copy decompiled implementation. Reverse engineering for interoperability/analysis and clean-room reimplementation must be handled within applicable law and any license/terms that can be verified.

## Next technical path

1. Obtain the official `v2.1.1.apk` release asset and verify SHA-256:
   `9df55d5cffb640c78e2d80e2d13c302426daa0593df4cf08b330bf3e97174f7d`.
2. Decode manifest/resources with Apktool; inspect DEX with JADX; inventory native libraries and embedded engines.
3. Identify package ID, activities, services, VPN service, protocol engine, JNI boundaries, config formats, persistence, background scheduling and subscription endpoints.
4. Search the decompiled output for source maps, debug metadata, embedded assets and build identifiers. Check whether symbols/line tables or unobfuscated class/method names survive.
5. Build a maintainable independent Android project in this branch if the original buildable source remains unavailable. Preserve behaviour through documented interfaces and tests; do not treat decompiled output as a guaranteed rebuildable source project.

## Scope boundary

This branch is the isolated VlessForU Mod workspace. Do not import ProBel implementation or commits from the archived ProBel/AWG branches.
