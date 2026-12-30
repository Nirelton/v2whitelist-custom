# VFU 3.2.0 — persistent project checkpoint

> This file is the source of truth for resuming work after a chat/context switch. Update it after every meaningful implementation, build, failure, or verification. Never overwrite an approved requirement with an assumption.

## Goal
Create an Android-only VlessForU modification based on the original VlessForU 2.2.0. Deliver a testable APK for each completed stage. Do not claim feature correctness based only on compilation.

## Immutable base
- Upstream: VlessForU 2.2.0
- Original APK SHA-256: `0b57c690a36dcfde6d130c2931063e6c6f4cf8d6397f85115d9dab74e0ec927f`
- Original APK size: 44,645,590 bytes
- Original package: `com.vlessforu.vpn.debug`
- Original versionCode: 221
- Original versionName: `2.2.0`
- minSdk 26; targetSdk 35; compileSdk 37
- Original 2.1.1 SHA-256: `9df55d5cffb640c78e2d80e2d13c302426daa0593df4cf08b330bf3e97174f7d`. **Forbidden as implementation base.**
- The 2.2.0 APK hash must be checked in the build pipeline before any patching. A repository snapshot or old fork APK is not proof of the correct base.

## Output identity
- Android package: `com.vlessforu.vpn.custom`
- App label: `VFU`
- Android versionName: `3.2.0`
- Main-screen visible version: `3.2.c`
- versionCode 320 is a proposed progression, not yet explicitly confirmed by the user. If implementation requires a value, use 320 and record it as an implementation choice.

## Approved feature scope and order
1. Identity/version as above.
2. Combined Stage 2: subscription refresh fallback plus Telegram promotion removal. Try the primary refresh method first; use Yandex only as fallback if the primary update/connection fails. Avoid duplicate concurrent refreshes and races. Remove Telegram ads, promotional dialogs and subscribe prompts where present, while preserving legitimate Telegram-related functionality and error/help links.
3. Conservative scanner/reconnect improvements only:
   - remove 30 s and 60 s reconnect delay tiers if present;
   - preserve the currently working TUN while searching/reconnecting; do not tear it down before replacement is ready;
   - improve weak-network scan/reconnect reliability without broad rewrites.
4. Multiple subscriptions with per-subscription enable/disable for scanning. Do not physically merge subscriptions. The visible server list must reflect sources participating in the current scan.
6. On subscription import/add, allow destination selection: whitelist, blacklist, or both.
7. Four modes: WARP / BLACK / WHITE / AUTO. WARP configs must remain isolated from normal subscriptions/server lists. WARP mode scans/connects only WARP configs and preserves tunnel. BLACK/WHITE exclude WARP configs. AUTO follows native 2.2.0 behavior plus enabled subscriptions and optionally prioritized local configs. Visible server list must exactly match the scan candidate set.
8. The four-position selector is deferred to the final stage. Do not reuse the old Compose helper or old selector implementation.

## Implementation constraints
- Start from the exact 2.2.0 base. No porting old 2.1.1 patches.
- Do not execute/copy old patch scripts, Compose helpers, legacy normalizers, old CI assertions/workflows, or previously modified APKs as implementation.
- Old work may be inspected only for understanding failure history, never treated as implementation.
- Inspect actual 2.2.0 APK structures before changing them. Prior JADX audit had about 126 decompilation errors; use Apktool/smali where Kotlin decompilation is unreliable.
- 2.2.0 notable changed/new areas from prior audit: WarpGenerator, WarpSync, WarpSetupWorker, WarpConfig, ServerRace, ServerRepository, ModeBarKt.ModeBar, ModeToggleSwitch, custom DNS/DoH/Fake DNS, RouteScript, Google region check, onboarding and VLESS/Trojan import changes. Verify exact current structure before relying on these names.
- One feature per stage/commit; separate APK per stage.
- Minimal gates: successful build, signing, package/version verification, and launch. Emulator feature interaction is optional and must not block a build.
- User's phone test is the acceptance gate for actual behavior.
- Keep Android APK only. No iOS/Windows builds or unrelated work.

## Work protocol requested by user
- After the user says “работай, жду APK”, do not send empty progress messages or require repeated “продолжай/работай дальше” prompts.
- In the active work turn, continue through implementation, build, error correction, and rebuild until a testable APK is ready, as far as the execution environment permits.
- Do not claim background work continues after a response ends. If a hard platform/tool/session limit prevents completion, state the exact blocker and preserve the checkpoint.
- Report evidence precisely: STATIC = source inspected; BUILT = APK built; SIGNED = signature verified; LAUNCH = app launched; USER-VERIFIED = user confirmed feature behavior. Never conflate these states.
- Do not send an APK until the exact artifact exists and its path is verified in the current runtime.
- Update this checkpoint with commit hashes, workflow/run IDs, APK artifact names/paths, hashes, test results, failures, and next action.

## Previous failure lessons — do not repeat
Earlier 2.1.1-derived work suffered from Compose ABI/runtime issues:
- `TextAlign.Companion` NoSuchFieldError
- `TextAlign(0)` internal constructor compile failure
- Compose ABI normalizer hacks, missing `BackgroundKt`, Modifier singleton field naming issues
- Apktool smali invoke/register syntax errors
- Some builds compiled/signed but UI buttons did not work; one build crashed, another failed compilation.
- Historical build #539 had working buttons but missing labels and delayed mode sync. This is not a base and does not authorize reusing its selector.
The above are warnings about approaches, not instructions to patch unrelated code.

## Stage 0 inspection results (2026-12-30)
- Added fresh workflow `.github/workflows/vfu-320-stage1.yml`; commit `ee0874d107f5368c89fb65be933b0ae6406ae78c`.
- GitHub Actions run `52689492628` completed the exact 2.2.0 download and SHA-256 verification; artifact `vfu-2.2.0-stage0-inspection`, artifact ID `18214243767`.
- APK input verified: 44,645,590 bytes; SHA-256 exactly matches the immutable baseline.
- Apktool successfully decoded the original APK. Manifest package is `com.vlessforu.vpn.debug`; app label points to `@string/app_name`, whose value is `VlessForU`.
- Literal package references in decoded XML are limited to manifest package, dynamic receiver permission, and two provider authorities; all must be updated consistently.
- No literal `2.2.0` string was found in `res/values/strings.xml`; main-screen `3.2.c` location is not yet identified. Need targeted smali/JADX inspection before claiming the visible version label is patched.
- The inspection artifact is available locally at `/mnt/data/vfu-stage0.zip` in the current runtime; it is an analysis artifact, not a test APK.

## Stage 1 identity APK completed (2026-12-30)
- New strict patcher: `tools/vlessforu-port/stage1_identity.py`; it validates exact 2.2.0 anchors and fails closed on unexpected manifest/smali structure.
- Stage 1 changes only: package `com.vlessforu.vpn.custom`, app label `VFU`, Android `versionCode=320`, `versionName=3.2.0`, main-screen title `VFU 3.2.c`, logo accessibility label `VFU Logo`. No networking/scanner/WARP/subscription logic changed.
- Build workflow: `.github/workflows/vfu-320-stage1-build.yml`; legacy multiplatform `debug_builds.yml` is excluded from this branch. Emulator test was removed from the build critical path because it delayed artifact delivery; a separate optional emulator smoke-test run remains pending from earlier attempt.
- Successful build run: `52690647951` (workflow conclusion success); artifact `VFU-3.2.0-stage1-test-apk`, artifact ID `18215244977`.
- APK: 44,828,023 bytes; SHA-256 `00a83d5988d65f11b949343b5782f2aa887d140f7a36473e9bd95b6d6a13402c`. Apktool rebuild succeeded, `apksigner verify` succeeded, `aapt dump badging` confirmed package/version/label. Local current-turn copy: `/mnt/data/VFU-3.2.0-stage1.apk`.
- Status: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. App launch on emulator not yet confirmed. Feature acceptance on user's phone is not yet confirmed. This APK contains only Stage 1 identity changes; no Stage 2+ features are included.

## Corrected Stage 1 APK r2 (2026-12-30)
- User clarified the main-screen identity layout: app title must be exactly `VFU`; short version must be a separate line/value `v3.2.c`, replacing `v2.2.0`. No version suffix appended to the `VFU` title.
- Patcher now changes `MainActivityKt` title to `VFU` and `AppUpdateManager` short-version fallback from `v2.2.0` to `v3.2.c`. Technical manifest `versionName=3.2.0` remains unchanged.
- Corrected workflow run `52693768749` succeeded; artifact `VFU-3.2.0-stage1-r2-test-apk`, artifact ID `18216153872`.
- Corrected APK size 44,828,023 bytes; SHA-256 `35a96933144a365769dd87d891358a3f0a3ba77f391c055b0c8854941639e4a8`. Signature verified; `aapt` confirmed package `com.vlessforu.vpn.custom`, versionCode 320, versionName 3.2.0, app label VFU. Patcher's strict checks confirmed main title `VFU` and short-version literal `v3.2.c`.
- Local APK: `/mnt/data/VFU-3.2.0-stage1.apk` (verified present in current runtime).
- Status: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Emulator launch and real-phone display are not yet confirmed. This is still identity-only Stage 1.

## Current checkpoint (last confirmed)
- Branch: `vfu-3.2.0-2.2.0-clean`
- Repository: `Nirelton/v2whitelist-custom`
- Branch creation base commit: `47c8243cfedb656c39b21a49d0d71e41bda80b99`
- Registry commit: `0f91ccc9c9837d9a36bef623825b249a92d6fcd1`
- Plan commit: `7f39e170132c3236fb32ce674fc74fae5b1591a7`
- Added `tools/vlessforu-port/patch-registry.json` (schema v2) with immutable base, output identity, approved stages, and prohibition on historical 2.1.1 patches.
- Added `tools/vlessforu-port/PROJECT_3.2.0_PLAN.md` with staged plan and evidence levels.
- No new APK has been confirmed or delivered for this clean 3.2.0 track yet.
- Exact 2.2.0 APK source/download location and reproducible build pipeline still need to be verified. Do not assume the branch's current files contain the exact APK.

## Next action
1. Verify branch contents and find the authoritative original 2.2.0 APK source/location.
2. Create a completely fresh Stage 0 workflow that downloads the APK and verifies the exact SHA-256 before extraction.
3. Extract and inspect manifest/resources/DEX/smali; record evidence.
4. Implement Stage 1 identity only, build/sign/verify/launch, and produce a test APK.
5. Continue one approved feature stage at a time, updating this file after each meaningful result.


## Stage 2 scope update (2026-12-30)
- User explicitly requested Telegram advertising removal to be bundled with the next stage rather than delivered separately.
- Stage 2 now contains two tightly scoped changes: (a) primary subscription refresh with Yandex fallback only on primary failure/unavailability, with per-subscription results and duplicate/race protection; (b) removal of Telegram promotional UI, ads, subscribe prompts and promotional popups.
- Preserve functional Telegram links/import/open actions and Telegram-related error/help guidance. Do not blanket-delete all Telegram strings or disable unrelated Telegram functionality.
- Static inspection of the exact 2.2.0 UI bytecode found explicit promotional entry points: `MainActivityKt` invokes `TelegramChannelButton(...)` and `ModeBarKt.TelegramPromoDialog(...)`; the dialog title resolves through resource `tg_title` (`0x7f0c01e9`). `MainActivityKt` also collects `MainViewModel.showTelegramPromo`. Resources include `telegram_button`, `tg_subscribe`, and `tg_title`. These are confirmed promo-related UI candidates, but exact `ModeBarKt` and `MainViewModel` implementation/call paths still need full decode before patching. Remove both the channel promo button and popup, and prevent the promo state from reopening it; preserve unrelated Telegram import/open/error flows.
- The current Stage 2 implementation is not yet started or built. Next action: inspect exact 2.2.0 subscription refresh call graph plus full `ModeBarKt`/`MainViewModel` Telegram promo paths, then implement both in one Stage 2 patch/build.
