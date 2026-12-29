# VlessForU version-aware APK porting

This workspace is the stable porting layer for future upstream APK releases. It is separate from the historical 2.1.1 patch experiments.

## Rules

1. **Pin the input.** Every upstream release is recorded by exact download URL, SHA-256, package, versionCode/versionName, minSdk/targetSdk and compileSdk. Never patch a moving URL without verifying its hash.
2. **Analyze before editing.** Download, verify, Apktool-decode and JADX-decompile the exact APK. Save manifest, resources, DEX inventory, native libraries and relevant class/method signatures as CI artifacts.
3. **Map semantics, not old offsets.** Locate a feature by class/method descriptors, call graph and surrounding instruction structure. R8 synthetic class suffixes, register numbers, Compose ABI and line directives are not stable interfaces.
4. **Use one feature per patch module.** Each patch has a declared supported upstream version, preconditions, exact target count, idempotency rule, postconditions and rollback boundary. If an anchor differs or appears an unexpected number of times, fail closed.
5. **Do not combine unrelated changes.** Build a minimal APK after each approved feature; only then add the next patch.
6. **Keep the upstream APK immutable.** Store all changes in a version-specific adapter branch. Never edit the original artifact or the historical 2.1.1 scripts in place.
7. **Verify at several levels.** Apktool rebuild, apksigner verify, package/version/manifest checks, final APK re-decode, Android runtime/linkage smoke test, direct UI interaction tests, then user-device confirmation.
8. **Separate evidence.** Static checks, CI compilation, emulator launch and real-device behaviour are different statuses. A feature is not “working” until its actual behaviour has been observed.
9. **Respect scope.** No scanner, subscription storage, WARP, reconnect or selector changes unless explicitly approved for that release.

## Current baseline

See `../../PORTING_AUDIT_2.1.1_TO_2.2.0.md` and `versions.json`.

The analysis workflow on branch `analysis/v2.2.0` is pinned to upstream 2.2.0 and produces decompiled analysis artifacts. It does not modify or package a custom APK.

## Patch module contract

Each future patch should expose:

- `supported_versions`: exact upstream version(s) and SHA-256.
- `preflight`: expected files, method descriptors, field descriptors and unique anchor counts.
- `apply`: one minimal change, with no unrelated refactoring.
- `postflight`: prove the intended code is present exactly once and old conflicting path is absent.
- `test`: targeted static check plus runtime/UI test where applicable.
- `rollback`: restore the original target file or regenerate from the untouched upstream APK.

A patch for 2.1.1 is not considered compatible with 2.2.0 until the 2.2.0 adapter and its tests exist.
