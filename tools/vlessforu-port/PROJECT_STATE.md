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
- Latest registry commit: `63fa88e3141925751d86803d6b301b2127076df4`
- Latest plan commit: `4aefa3a37173a20720eea80753375671bae67d7e`
- Added `tools/vlessforu-port/patch-registry.json` (schema v2) with immutable base, output identity, approved stages, and prohibition on historical 2.1.1 patches.
- Added `tools/vlessforu-port/PROJECT_3.2.0_PLAN.md` with staged plan and evidence levels.
- Stage 1 corrected identity APK and Stage 2 combined Yandex/Telegram APK have both been built and signed from the verified original 2.2.0 input.

## Next action
1. Stage 1 identity is built; Stage 2 Yandex fallback + Telegram promo removal is built and signed. Phone launch/feature acceptance is pending.
2. Proceed to Stage 3: inspect exact 2.2.0 scanner/reconnect flow, confirm whether 30s/60s backoff tiers exist, and preserve the active TUN while probing.
3. Continue one approved feature stage at a time; update this checkpoint with every build, hash, workflow result and failure.


## Stage 2 scope update (2026-12-30)
- User explicitly requested Telegram advertising removal to be bundled with the next stage rather than delivered separately.
- Stage 2 now contains two tightly scoped changes: (a) primary subscription refresh with Yandex fallback only on primary failure/unavailability, with per-subscription results and duplicate/race protection; (b) removal of Telegram promotional UI, ads, subscribe prompts and promotional popups.
- Preserve functional Telegram links/import/open actions and Telegram-related error/help guidance. Do not blanket-delete all Telegram strings or disable unrelated Telegram functionality.
- Static inspection of the exact 2.2.0 UI bytecode found explicit promotional entry points: `MainActivityKt` invokes `TelegramChannelButton(...)` and `ModeBarKt.TelegramPromoDialog(...)`; the dialog title resolves through resource `tg_title` (`0x7f0c01e9`). `MainActivityKt` also collects `MainViewModel.showTelegramPromo`. Resources include `telegram_button`, `tg_subscribe`, and `tg_title`. These are confirmed promo-related UI candidates, but exact `ModeBarKt` and `MainViewModel` implementation/call paths still need full decode before patching. Remove both the channel promo button and popup, and prevent the promo state from reopening it; preserve unrelated Telegram import/open/error flows.
- Stage 2 is built and signed. See the Stage 2 combined APK section below for exact artifact, hash, and evidence. Stage 3 is next.


## Stage 2 combined APK completed (2026-12-30)
- Scope: Yandex subscription-refresh fallback plus Telegram promotion removal, combined at the user's request.
- Base remains immutable original 2.2.0; workflow re-downloads it and verifies SHA-256 `0b57c690a36dcfde6d130c2931063e6c6f4cf8d6397f85115d9dab74e0ec927f` before decode.
- Source call path: `ServerRepository.refreshFromNetwork` tries native `tunnel` and `direct` routes; added `yandex-fallback` as the final route in that route list. Existing `ServerRepository.syncMutex` remains in place.
- Yandex route uses `translate.yandex.ru/translate?lang=en-ru&view=compact&url=...`, extracts subscription content from `<pre>` or sanitized plain text, validates that supported config URIs exist, stores Yandex session cookies, detects SmartCaptcha and uses a WebView silent pass plus foreground interactive dialog when an Activity is available. If captcha is not solved or response has no supported configs, the route fails closed rather than importing HTML.
- Telegram promo UI: removed exactly 2 `TelegramChannelButton` invocations and 3 `TelegramPromoDialog` invocations from the confirmed main-screen call paths. Telegram import and non-promotional functionality remain untouched.
- Stage 2 patch report: `STAGE2_PATCH_OK`; helper compiled into secondary `classes2.dex`; APK rebuild, signing and verification succeeded.
- Final retained-key workflow run: `52697095000`; artifact ID `18217298886`; artifact name `VFU-3.2.0-stage2-yandex-telegram-test-apk` (contains the APK, reports and test keystore for subsequent stages).
- APK size: 44,832,201 bytes. SHA-256: `e9e055a7be0a2186a8da50da7d63d57a621345b30a1b0eff238e161a630ff886`.
- Package: `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; app label `VFU`; visible short version remains `v3.2.c`.
- Local verified artifact path: `/mnt/data/VFU-3.2.0-stage2-built.apk`. The Stage 2 test signing keystore is included in artifact `18217298886` as `work/vfu-test.keystore`; Stage 3+ must reuse it for update compatibility.
- Signing note: Stage 1 and Stage 2 were signed with different ephemeral keys; if Stage 1 was installed, uninstall it before installing Stage 2. Stage 2's key is retained in artifact `18217298886` for later stages. Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Emulator launch is not confirmed. Yandex fallback and Telegram removal still require user phone testing; do not mark USER-VERIFIED.
- Next: Stage 3 conservative scanner/reconnect optimization, preserving the existing TUN and checking whether 30s/60s backoff tiers exist before modifying anything.


## Stage 2 OkHttp runtime compatibility rebuild (2026-12-30)
- User device report showed `NoSuchMethodError: OkHttpClient$Builder.connectTimeout(Duration)` from `YandexTranslateInterceptor.createClient` during ViewModel construction. This is a binary API mismatch at helper startup, not a subscription URL/network failure.
- Rebuilt helper with explicit legacy OkHttp timeout overloads `connectTimeout(long, TimeUnit)`, `readTimeout(long, TimeUnit)`, and `callTimeout(long, TimeUnit)`; no `Duration` overload is used.
- Updated build workflow to restore the Stage 2 test keystore from prior run artifact 18217298886 instead of generating a new key, preserving update-signature compatibility.
- Successful workflow run: 52699437877; artifact ID: 18219143727; artifact name: `VFU-3.2.0-stage2-yandex-telegram-test-apk`.
- APK: 44,832,201 bytes; SHA-256: `d940f4ebbccbdd0a3a7a535dc478481369dcee8829484315a55345bf39684417`.
- Local path: `/mnt/data/VFU-3.2.0-stage2-okhttp-fix.apk`.
- Package/version/label verified: `com.vlessforu.vpn.custom`, versionCode 320, versionName 3.2.0, label VFU. APK signing verification succeeded in workflow. Same retained Stage 2 keystore was used.
- Status: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Device launch and Yandex fallback runtime behavior still require user verification.


## Stage 2 OkHttp implementation change (2026-12-30)
- User reported the second APK still crashes with effectively the same runtime linkage error. The previous timeout-overload-only change was insufficient and must not be treated as a fix.
- Changed implementation strategy: the Yandex helper now creates the client with only `new OkHttpClient.Builder().addInterceptor(...).build()`; all custom timeout configuration is removed. The helper also uses the legacy `ResponseBody.create(MediaType, String)` factory order to reduce binary API mismatch risk.
- Added a CI DEX guard that fails if the helper contains references to `connectTimeout`, `readTimeout`, `callTimeout`, or `java/time/Duration`.
- Commits: helper builder change `1d83e8685eaed1b4f1cb19a5db7f413ad4600d22`; workflow + DEX guard `9eaeea95ef4844be896df759871dffdab55384ef`; legacy ResponseBody factory signature `17278b207f8e2e6ff4062ded9bdc9bc4495f4ce0`.
- New Stage 2 workflow run with final source: `52700809682` (run 18), artifact expected under `VFU-3.2.0-stage2-yandex-telegram-test-apk`. At checkpoint time the run was in progress at helper compilation; no APK artifact or SHA-256 has yet been confirmed.
- Do not deliver the previous APK as a fix. Only deliver the new artifact after successful build, signature verification, package/version checks and exact artifact download/path verification.


## Stage 2A Telegram-only APK and launch smoke test (2026-12-30)
- User corrected the stage order: remove Telegram promotion first; implement Yandex subscription-refresh fallback only in a separate next stage. Do not bundle Yandex networking into the Telegram-only APK.
- Added strict patcher `tools/vlessforu-port/stage2a_telegram_only.py`. It applies Stage 1 identity, removes exactly 2 `TelegramChannelButton` and 3 `TelegramPromoDialog` callsites, fails if those anchors change, and fails if any Yandex fallback/interceptor reference is present.
- Added workflow `.github/workflows/vfu-320-stage2a-telegram-build.yml` with two jobs: immutable 2.2.0 SHA-256 verification, decode/patch/rebuild/sign/artifact; then install and launch on Android API 35 x86_64 emulator, inspect Logcat for app crashes, and confirm the app process remains alive after 20 seconds.
- Build run: `52702506217`; build job `163105068104` completed successfully. Artifact ID `18219818515`, name `VFU-3.2.0-stage2a-telegram-only-apk`.
- APK: 44,828,023 bytes; SHA-256 `4214910633f172106c5fdb3da75ad4be6fce5e8f9f718561320df141ea2e89c5`; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU. Signed with the retained Stage 2 key to preserve update signature compatibility.
- Local verified APK: `/mnt/data/VFU-3.2.0-stage2a-telegram-only.apk`.
- Contents check: only primary `classes.dex`; no secondary Yandex helper DEX. Build report confirms `yandex_fallback=NOT_INCLUDED` and original subscription networking unchanged.
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Launch smoke job `163105460450` was still running at checkpoint time; do not mark LAUNCH until the emulator job returns success. The APK is available for user testing regardless, but app launch is not yet confirmed.
- Next stage after Telegram-only acceptance: implement Yandex subscription refresh as a separate patch and retain the same startup smoke test.


## Stage 2B Yandex fallback APK (2026-12-30)
- User confirmed Stage 2A Telegram-only APK works, then requested Yandex fallback as a separate stage plus multiple checks.
- Stage 2B starts from the immutable 2.2.0 source and reapplies the confirmed Stage 2A Telegram-only patch before adding Yandex. Thus promo UI stays removed, and Yandex code is not part of the known-good Stage 2A build.
- Added patcher `tools/vlessforu-port/stage2b_yandex_fallback.py`: preserves native `tunnel` and `direct` routes and adds `yandex-fallback` last; adds Activity/context lifecycle bridge; runs non-blocking startup self-test from MainActivity.
- Added startup self-test in `YandexTranslateInterceptor.startupSelfTest()`: tests extraction of VLESS from HTML `<pre>`, plain VMess text, rejection of CAPTCHA HTML and empty content, and construction of the runtime OkHttpClient. It makes no network request and catches/logs errors instead of crashing startup. Log marker on success: `YFU_YANDEX_SELFTEST_OK`.
- Added emulator workflow job: install APK on Android API 35 x86_64, launch, wait 25 seconds, reject fatal Logcat exceptions, require the process to remain alive, and require the Yandex self-test success marker. Separate DEX guard rejects OkHttp timeout/Duration references.
- Workflow: `.github/workflows/vfu-320-stage2b-yandex-build.yml`; run `52706651134`; build job `163118589399` succeeded. Emulator job `163118961435` was still running at checkpoint time; do not mark launch/self-test success until its conclusion is confirmed.
- Artifact ID `18222846290`, name `VFU-3.2.0-stage2b-yandex-test-apk`.
- APK: 44,836,297 bytes; SHA-256 `d55ace75fa27979238e3cca47fa8558a45cfa4772a8d981612ca0378f41c6ea7`; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU. Signed with retained Stage 2 key.
- Local APK path: `/mnt/data/VFU-3.2.0-stage2b-yandex.apk`.
- Evidence: original source hash verified; Stage 2B patcher passed; helper compiled; DEX guard passed; APK rebuilt, signed and package/version checked. Emulator startup/self-test pending at checkpoint. User-device Yandex network fallback still needs real subscription testing; parser+OkHttp self-test is not a live Yandex network test.
- Keep Yandex fallback as last route only; do not alter native refresh routes unless device logs prove a defect.


## Stage 2B revision 2: expanded OkHttp runtime self-test (2026-12-30)
- Extended startup self-test to exercise OkHttp `Request.Builder().url().header().build()` and `ResponseBody.create(null, String).string()` in addition to parser vectors and `OkHttpClient.Builder.addInterceptor().build()`. This catches the common runtime ABI linkage points before any real subscription refresh is attempted.
- Corrected Stage 2B patcher file after CI found an accidental literal escaped newline at EOF; corrected patcher now passes the decode/patch job.
- Workflow run: `52707039450`; build job `163119863668` succeeded; emulator job `163120326788` still in progress at checkpoint.
- Artifact ID: `18221289150`; artifact name `VFU-3.2.0-stage2b-yandex-test-apk`.
- Updated APK: 44,836,297 bytes; SHA-256 `1857458e729d82221594c288503416cc524f5e614974767fe54f3caa49bb6d24`; local path `/mnt/data/VFU-3.2.0-stage2b-yandex.apk`.
- DEX static guard and patcher passed; APK signature and metadata checks passed. User-device Yandex network fallback is still not verified until an actual subscription update is tested.


## Stage 2C legacy Yandex integration on known-good Stage 2A (2026-12-30)
- User requested replacing the crashing Stage 2B Java/OkHttp helper with the Yandex integration approach that worked in the historical 2.1.1 build.
- Stage 2C starts from the immutable original 2.2.0 APK, applies the user-confirmed Stage 2A Telegram-only patch, then applies the historical Yandex smali integration and its existing WebView helper. This is a deliberate user-approved exception to the earlier historical-patch prohibition; no 2.1.1 APK was used as the build base.
- Reused `tools/vlessforu-build/patch_yandex.py`, `YandexCaptchaWebView.java`, and `compile_yandex_webview.sh`. Yandex client is created via the app's own `Http.direct(J)` and built-in OkHttp classes; no separately compiled OkHttp 4.12.0 helper or startup self-test is injected.
- Patcher checks passed against 2.2.0: native refresh method anchor, `Http.direct(J)`, final `yandex-fallback` route, and WebView CAPTCHA bridge. Stage 2A Telegram promo removal was reapplied unchanged.
- Workflow: `.github/workflows/vfu-320-stage2c-legacy-yandex-build.yml`; run `52710897005`; build job `163132569128`; all 13 build/sign/upload steps completed successfully.
- Artifact ID `18224525518`, artifact name `VFU-3.2.0-stage2c-legacy-yandex-test-apk`.
- APK: 44,832,201 bytes; SHA-256 `96d0f205db23a2d0ff816cdf72bc494ea933ebd5e08e9a954ac90129d9a7f2d2`; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU. Signed with retained Stage 2 key, matching Stage 2A signing lineage.
- Local verified APK: `/mnt/data/VFU-3.2.0-stage2c-legacy-yandex.apk`. APK contains primary `classes.dex` and only the small legacy WebView `classes2.dex` (8,852 bytes).
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Emulator launch is not claimed; prior emulator failure was infrastructure-level (`emulator-5554` never appeared). User must verify app launch and actual Yandex subscription refresh on device.
- Next: user test Stage 2C. If launch works, test Yandex fallback by updating a subscription in conditions where native tunnel/direct refresh fail. If it crashes, capture the exact Android crash stack before modifying the legacy path.


## Stage 4A current checkpoint (2026-12-30)
- Current candidate APK: `VFU-3.2.0-stage4a-warm-priority.apk`.
- Change: existing warm-start shortlist expanded from 2 to 4 previously saved/recently alive profiles. All other scan candidates remain eligible; no server pool is removed.
- Workflow run `52767666105`, artifact `18248027966`, head commit `aa070a2c8965768bd464276c34ec3a8b63add388`.
- APK SHA-256 `e2dcefeba8e1e19322c76307a03260f8f710f6091b02cb59490351d0dc248710`; size 44,832,201 bytes; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU.
- Build, signature, package/version checks passed. User phone validation pending.
- Next: use phone test results to validate warm-start benefit and reconnect behavior. Then proceed to per-subscription scan toggles (Stage 5), per-subscription routing (Stage 6), and WARP/BLACK/WHITE/AUTO isolation and selector (Stage 7).


## Current checkpoint: Stage 4A + Stage 5/6 candidate (2026-12-30)
- Current test APK: VFU-3.2.0-stage4-6-subscriptions.apk.
- Stage 4A: warm-start candidate shortlist 2→4. Retry 0/5/10 seconds, DNS/Google semaphore 9, 4-second URL probe timeout and TUN lifecycle preserved.
- Stage 5: persistent per-subscription scan enable/disable, all enabled non-local subscription profiles merged into the common scan pool, namespaced IDs, per-source ping persistence, refresh/mode-change pool rebuilds. Active-source radio retained.
- Stage 6: add-form selector for BLACKLIST / WHITELIST / both; per-source assignment persisted and applied against current global mode. Duplicate URL does not overwrite an existing assignment.
- Four-position WARP/BLACK/WHITE/AUTO selector intentionally not implemented. No WARP-mode rewrite in this build.
- Workflow run 52773758072, artifact 18249299672, commit 9e94e59b64f976dc8fc3bc8c3ece1e3bca90840d.
- APK SHA-256 49ca81a9b29083c59f9d82fc093983d235e9771223af073c5675af49c08ddabf; size 44,832,201 bytes; package com.vlessforu.vpn.custom; versionCode 320; versionName 3.2.0; label VFU.
- Build, signature, package/version and static integration checks passed. Phone validation pending; do not claim new controls or multi-source scanning are runtime-verified yet.
- Next checkpoint after phone validation: if Stage 5/6 behavior is stable, begin the deferred four-position WARP/BLACK/WHITE/AUTO selector. Keep all future builds rooted in immutable original 2.2.0 plus ordered patch scripts.


## Stage 7 correction and performance build (2026-12-30; runtime validation pending)
- User reported Stage 5/6 UI mismatch: per-subscription scan toggle was rendered below each source instead of replacing its radio selection; ЧС/БС assignment control was not visible in the add-subscription form.
- Root cause confirmed in 2.2.0 Compose bytecode: Stage 5/6 inserted a second switch after SubscriptionRow, and the destination picker was gated by the add-button enabled condition.
- Stage 7 patcher: tools/vlessforu-build/patch_stage7_ui_v22.py. It replaces the non-local subscription radio with a compact scan switch in the same row position; tapping the row still selects the active source. Local tunnels retain their original radio selector. It removes the extra below-row switch and makes the ЧС/БС/both destination row unconditional inside the add-subscription form, between the input fields and action button.
- Scanner patcher: tools/vlessforu-port/stage7_performance.py. It expands the warm-candidate shortlist from 4 to 8, preserving ordering and the full fallback pool, and reduces failover backoff tiers from 0/5/10 seconds to 0/2/4 seconds. Native probe concurrency remains 9. Primary URL timeout (4s) and Cloudflare secondary retry (up to 2s) remain unchanged to avoid false negatives.
- Workflow now applies Stage 7 after Stage 5/6 and captures all nested VlessForUVpnService, ServerTester, ServerRace, FetchTunnel and ServerSelector smali classes in diagnostics.
- New APK build and runtime validation are pending. Do not treat Stage 7 as successful until the workflow build/signature checks pass and the user tests the APK on-device.


## Stage 7 build result (2026-12-30)
- Final workflow run: 52777480382; artifact: 18250414885; commit: 531d053f55c8edadc074dc5c94ea4b8fc2e1d44e.
- First Stage 7 build attempt failed because the compact row helper used an invoke register list wider than five registers. The next attempt preserved the original local-tunnel RadioButton but used high p-register aliases in the new call. Both were corrected: local tunnel path now calls the original RadioButton unchanged; non-local path uses the existing low local registers v1/v7 to invoke the compact scan switch.
- Final Apktool rebuild, helper DEX injection, signing with retained key, apksigner verification, package/version/label checks and artifact upload all passed.
- APK: VFU-3.2.0-stage7-subscription-scan.apk; package com.vlessforu.vpn.custom; versionCode 320; versionName 3.2.0; label VFU; size 44,832,201 bytes.
- SHA-256: 145bce279d52cbff2016a3032e56113925c140d5f991480bd5a17ebdb632e71e.
- Verified local path: /mnt/data/VFU-3.2.0-stage7-subscription-scan.apk.
- Stage 7 source guards passed: scan switch replaces the non-local subscription radio; the separate below-row switch is removed; the add-form destination picker is unconditional within the add form; warm shortlist 4→8; failover delays 0/5/10→0/2/4 seconds; native DNS/Google probe permits 9→12. Primary URL timeout and Cloudflare secondary retry remain unchanged.
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED + APK ZIP integrity verified. Phone runtime validation of the UI, source assignment, merged scan pool and actual speed improvement is still pending.


## Stage 7.1 destination wording refinement (2026-12-30)
- Destination control label refined to the exact user-facing wording "Куда добавить: " with description "Выбрать: ЧС, БС или оба режима".
- Final build run: 52777841251; artifact: 18252492112; commit: 2098150d9c2efe7868dc44e7ae4ff45855b6b7f5.
- Final APK SHA-256: 1e042e9ff508437d41783091d592fd78def10f5ded4c3d90951002b458b4696b.
- Final verified path: /mnt/data/VFU-3.2.0-stage7-subscription-scan.apk; size 44,832,201 bytes. Apktool rebuild, helper DEX injection, signing, apksigner and package/version checks passed; ZIP integrity passed.
- Phone runtime validation remains pending.


## Stage 8 rollback and 2.1.1/3.1.c regression restoration (2026-12-30)
- Reference build recovered from GitHub Actions run 52083091196 (branch vlessforu-mod), artifact 17964779798: original VlessForU 2.1.1, custom versionName 3.1.1 / UI 3.1.c, APK SHA-256 7a1a2f702976ade49d08a37060d217fb9bab4b7d5e6d3ab08aa8a3165ab3c761. Its Android 15 runtime smoke log shows MainActivity launched and app process remained alive.
- Proven 3.1.c subscription row structure: active-source RadioButton remains; compact Material3 Switch is rendered at the trailing edge inside the same SubscriptionRow; no extra switch row under the subscription. Local tunnels do not receive the subscription scan switch.
- Destination assignment control remains inside the add-subscription form and follows the original add-enabled/valid-input gate. Its label is "Куда добавить: ЧС + БС / Только ЧС / Только БС"; selection is saved only after successful add, and duplicate URLs retain prior assignment.
- Fixed Stage 7 launch regression: Compose SubscriptionRow reuses v1 during method execution. Passing v1 to SubscriptionScanRowUi was type-unsafe. Stage 8 saves the original Subscription in v26, then copies it into low register v0 before invoke instructions (DEX invoke register limit). Active-source radio is preserved.
- Fixed 2.1.1/3.1.c ping persistence regression: old updatePingsAllSubscriptions updated every source and then called updatePings$lambda with the merged _servers StateFlow and active subscription. This could persist the merged pool into one source, including local tunnels. Stage 8 updates each source separately, skips empty mapped ping sets, then rebuilds the merged _servers pool from source-local persisted caches. Local tunnels remain separately updated through _own.
- Source enumeration is deterministic and de-duplicated by source ID: published _subscriptions first, then _custom, with builtin appended last as the final fallback source. Builtin is filtered out of the first two collections before append; local tunnels are excluded from the aggregate pool. This preserves the accepted 2.1.1 behavior: direct/user subscription paths first, builtin last fallback.
- Profile IDs remain namespaced as __pool__:<source-id>:<profile-id>; warmCandidates now also matches legacy plain IDs from 3.1.c against the final profile-ID suffix. The 2.1.1 last-known-good server history therefore survives the ID migration. Warm history validity increased 6h->24h, while only the first eight warm candidates are tried before the unchanged full fallback pool.
- Scanner settings restored to conservative stable values: retry cadence 0/5/10 seconds, native probe concurrency 9, primary/secondary probe deadlines unchanged. No speculative aggressive timeouts. Stage 8 patch checks verify the warm ID migration, source order, per-source ping persistence and no aggregate-to-active write.
- Build run 52782914740 (commit c1c1ae947e0ecfd4fce5a3a7adb49f4de7632428) completed APK build/sign/metadata checks; artifact 18255350072. This build preceded the added Android emulator smoke step.
- Latest build run with emulator smoke and final inline Material3 switch implementation is pending; do not mark runtime launch verified until the Android 15 emulator test succeeds.

- Follow-up clarification from the user's accepted 2.1.1 behavior: builtin is not the first scan source; it is the last fallback after direct/user subscription paths. Stage 8 source enumeration now puts user subscriptions first and builtin last.
- Latest runtime smoke identified the saved-source register v26 as the high half of a wide pair v25/v26. Stage 8 now reserves a new local register by increasing SubscriptionRow .locals 39->40, saves the source in v39, and uses the safe low register v2 at the row-end invoke. Android 15 runtime smoke is pending for this correction.


## Stage 8 final build and Android 15 launch verification (2026-12-30)
- Final run: 52786189817; commit: fda163b977b1ee27e9a0a39c53fa77d2345e8d1e; artifact: 18255392145.
- APK: VFU-3.2.0-stage8-rollback-subscriptions.apk; package com.vlessforu.vpn.custom; versionName 3.2.0; versionCode 320; size 44,832,201 bytes.
- SHA-256: 6b2da83e68dff599dc4a18e351e7bee3a6bd77aa8743548756ee59f5690a3043.
- Apktool rebuild, helper DEX injection, retained-key signing, apksigner verification, package/version checks and APK ZIP integrity all passed.
- Android 15 emulator installed the APK, launched its launcher activity and kept PID 2158 alive for 20 seconds. Workflow emitted ANDROID_15_LAUNCH_SMOKE_OK; no VerifyError, FATAL EXCEPTION, Unable to start activity, or process-death pattern was found in the captured log.
- This verifies installation/startup only. Live VPN network performance, actual source refresh order on the user's carrier, and the subscription-sheet interaction still require device testing.
- Stage 8 final behavior: active-source radio preserved; per-source scan toggle rendered inline at the trailing edge of the same subscription row using the proven 3.1.c Material3 Switch layout; local tunnels excluded from the aggregate scan pool; add-form destination selector shown when add is enabled; user subscriptions before builtin last fallback; source-local ping persistence; legacy 3.1.c warm-ID migration; 24h warm history; stable 0/5/10 retry cadence and probe concurrency 9.


## Stage 9 user-reported UI and OkHttp crash correction (2026-12-31)
- User explicitly rejected all subscription RadioButtons. The Stage 9 row patch removes the Material3 RadioButton call entirely; the per-subscription scan Switch remains inline at the trailing edge. This intentionally removes the old active-source radio control.
- User reported the add-subscription destination selector appeared only after the WARP generator button finished loading. Root cause was an incorrect Compose visibility gate (if-eqz v4) around the picker, coupling it to another add-form state. Stage 9 removes the gate and skip label; selector is always rendered inside the add-subscription form and no longer depends on WARP generation or Add button enabled state.
- User APP-01 incident #5HA7B4: NoSuchMethodError: Request$Builder.url(String) in YandexTranslateInterceptor.intercept. Root cause: injected interceptor used a Kotlin/modern OkHttp fluent descriptor returning Request$Builder, while embedded 2.2.0 OkHttp ABI exposes url(String)V and header(String,String)V; its Request.Builder constructor is <init>(I)V, not the no-argument constructor used in Stage 3G. The same incorrect fluent descriptor was present in the CAPTCHA retry path.
- tools/vlessforu-build/patch_yandex.py now uses the exact embedded ABI in both request paths: Builder(int=0), url(String)V, header(String,String)V, then build(). Build-time assertions require exactly two constructors, two url calls, nine header calls, and two build calls with those exact descriptors; no Dispatcher linkage is permitted.
- Commits: UI 5946e5102b5bb48c27e168c783d2a94ce16c6736; OkHttp ABI 0ad1c53dff836a99196d64e1aae750b21f9e3530; workflow/name/guard update 5676bbb6be72875461eeb4be3a52b65f7ee699be.
- Stage 9 workflow: .github/workflows/vfu-320-stage4-6-subscriptions-build.yml, run 52932180822 (in progress at checkpoint write). Output APK is named VFU-3.2.0-stage9-ui-okhttp-fix.apk; do not distribute until build, signature, metadata, ZIP and Android launch checks pass.
- The reported OFFLINE cellular state and direct timeout / proxy authentication failure are separate network conditions; the fatal crash is the deterministic OkHttp method linkage mismatch above. The app must not crash when the network is offline, even if all refresh routes fail.
- Required verification: Stage 9 UI patch must fail if any RadioButton remains in SubscriptionRow or if the destination picker gate returns; Yandex patch must fail if fluent/modern OkHttp descriptors return. Android 15 launch smoke is included, but a full device subscription refresh on the user's Android 16 phone is still the acceptance test.


## Stage 9 final OkHttp correction and verified APK (2026-12-31)
- Android 15 runtime smoke exposed the second half of the same Yandex interceptor ABI mismatch: Request.Builder has no declared build() method. The base APK instead creates Request directly with Request(Builder), descriptor <init>(Lokhttp3/Request$Builder;)V. The interceptor's first and CAPTCHA-cookie retry requests now both use that exact constructor.
- DEX class-data inspection confirmed the embedded ABI: Request.Builder declares <init>(I)V, url(String)V and header(String,String)V, but no build(); Request declares <init>(Builder)V and newBuilder(); Response.Builder does declare build()Response. The valid Response.Builder.build call is retained.
- Stage 9 patch assertions now require two Request(Builder) constructor calls, forbid Request.Builder.build, and require exactly one valid Response.Builder.build. The runtime crash was reproduced in Android 15 emulator before this correction, then the corrected build passed the runtime launch smoke without VerifyError, FATAL EXCEPTION, Unable to start activity, or NoSuchMethodError.
- Final workflow run: 52933853797, commit 5d89dad434a3fce83118a96025e7937695e5f7b4. All build, signing, metadata and Android 15 runtime launch smoke steps passed.
- Final APK: VFU-3.2.0-stage9-ui-okhttp-fix.apk; package com.vlessforu.vpn.custom; label VFU; versionName 3.2.0; versionCode 320; size 44,832,201 bytes; SHA-256 b2f9f6b617ab07c11285447a2ed577aac9c7b280f1e21782e43826250053b3ac.
- UI assertions passed: no RadioButton invocation in SubscriptionRow; inline per-subscription scan Switch remains; add-form destination selector is unconditional and independent of WARP generation/add-button state.
- Real-device acceptance remains: verify the add-form selector appears immediately on the Xiaomi Android 16 device, scan toggle is visible in each subscription row, and refresh works through the Yandex route when normal paths fail. Emulator launch smoke is not a full carrier-network test.


## Stage 10 legacy subscription-cache sanitation (2027-01-01; implementation committed, build pending)
- Rechecked the actual Stage 9 source and Stage 5/6 patch. The scan-toggle setter already calls `rebuildScanPool()`; this is not the missing invalidation.
- Confirmed the real stale-data path: Stage 8 corrected future ping persistence but did not remove legacy `__pool__:` profile IDs already stored in per-subscription MMKV caches by earlier merged-pool writes.
- Added `tools/vlessforu-build/stage10_cache_sanitizer.py`. It filters only synthetic `__pool__:` IDs from each source-local cache and persists the cleaned list using the original `ServerRepository.persist(subscription, list)` method, only when entries were actually removed.
- Sanitization runs before aggregate pool construction, before per-source ping mapping, and when rendering active/custom source lists. Ordinary profile IDs and local tunnels are not targeted.
- Workflow now builds a separately named Stage 10 APK from the immutable 2.2.0 base with the complete accepted Stage 2/3/4/5/6/7/8/9 patch chain, then performs signing, metadata checks and Android 15 launch smoke.
- Local patcher syntax and a synthetic smali-anchor fixture passed. Full Apktool/DEX build and runtime smoke are pending; do not deliver an APK until CI succeeds and the downloaded artifact hash matches the workflow report.


## Stage 10 first CI attempt and workflow correction (2027-01-01)
- The new cache-sanitizer patch itself passed against the actual decoded 2.2.0 APK. The complete Stage 2A/2D/3/4/5/6/7/8/9 patch chain and Apktool rebuild also succeeded.
- First Stage 10 CI run: 53107064795. Signing failed because the workflow filename rename updated only the first occurrence; the DEX injection and signing steps still referenced the old Stage 9 filenames. This produced a malformed output path, not a smali/DEX or APK compilation failure.
- Corrected every remaining Stage 9 output/artifact filename reference to the Stage 10 name. A clean rebuild and launch smoke are required before delivery.


## Stage 10 cache sanitizer build result (2027-01-01)
- Final build run: 53107214093; source commit: 0ca898bd8c33d5a7d3534241401c843e318d81a4; artifact ID: 18388742019; artifact name: `VFU-3.2.0-stage10-cache-sanitizer-test-apk`.
- Stage 10 patcher passed against the actual decoded immutable VlessForU 2.2.0 APK. It removes only legacy synthetic `__pool__:` IDs from per-source caches and persists each cleaned source list through the original `ServerRepository.persist(subscription, list)` method.
- Complete patch chain passed: Stage 2A Telegram removal, Stage 2D Yandex fallback, Stage 3 reconnect/probe/TUN guards, Stage 4A warm priority, Stage 5/6 subscriptions and destination assignment, Stage 7 UI/performance, Stage 8 per-source ping persistence, Stage 9 UI and embedded OkHttp ABI correction, Stage 10 cache sanitation.
- Apktool rebuild succeeded. Retained Stage 2 signing key restored successfully. CI `apksigner verify` and `aapt dump badging` passed. Package `com.vlessforu.vpn.custom`, label `VFU`, versionCode `320`, versionName `3.2.0`.
- APK size: 44,832,201 bytes. APK SHA-256: `5ceae71fd6d77774e287183d15af350268f95e4eda7a8a5d0e265031a2cd80b6`.
- Artifact ZIP SHA-256: `5ce2ca7078c2ef57f366d965aa9ae48c4fe79e18f7ed1d11af53aaa7fbc334b3`.
- Local verified APK: `/mnt/data/VFU-3.2.0-stage10-cache-sanitizer.apk`. APK ZIP integrity check passed locally.
- Android 15 launch smoke did not run: workflow attempted to launch AVD name `vfu-stage9-smoke` after creating `vfu-stage10-smoke`. This is a workflow naming error, not an app crash. Do not mark LAUNCH. Fix the remaining AVD name reference in the workflow before using its emulator smoke result again.
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED + APK ZIP INTEGRITY VERIFIED. Runtime launch and actual subscription-cache cleanup behavior on the user's Xiaomi Android 16 device remain to be tested.


## Stage 11: restore 3.1.1 scan semantics and isolate source UI (2027-01-01; build pending)
- Compared the current 3.2.0 Stage 10 bytecode against the confirmed 3.1.1 patch strategy in `rework/from-user-confirmed-539`.
- 3.1.1's important rule: the scan entry must synchronously obtain the repository's current merged candidate list; it must not trust a stale list snapshot supplied by the active-subscription UI. Stage 11 applies this at the single `MainViewModel.testPingAll(List)` entry: rebuild the enabled-source pool, then replace the incoming list with `ServerRepository.getUsable()`.
- Per-subscription scan switches now use a Compose replace-group key derived from the subscription ID, preventing remembered state from being reused across different subscription rows when the active source changes/recomposition occurs.
- Per-subscription server-list lookup now resolves the requested ID against `getAllSourceSubscriptions()` and loads only that source's own cache. It no longer relies on `getActive()` or the published-list-only `SubscriptionStore.get(id)` path. Builtin and custom sources are resolved by ID; local tunnels remain separate.
- Existing Stage 10 sanitation remains in place and is applied to every source-local view.
- Android emulator smoke workflow AVD naming corrected (create path, AVD name, and launch name now agree).
- Build from immutable VlessForU 2.2.0, complete patch chain, signing, package/version checks and emulator launch smoke are required before delivery.


## Stage 11 build and smoke result (2027-01-01)
- Workflow run: 53109771107; commit: `0043d535bb8ffdbd37a21e7a59c5c04ff4c7745b`; artifact ID: `18389811192`.
- Stage 11 static patch checks passed on the immutable 2.2.0 source and the complete Stage 2A/2D/3/4A/5/6/7/8/9/10 patch chain.
- Restored the 3.1.1 scan-entry rule: every `MainViewModel.testPingAll(List)` call now rebuilds the enabled-source pool and uses a fresh `ServerRepository.getUsable()` list instead of the caller's possibly stale active-source snapshot.
- Compose scan-switch state is keyed by subscription ID. `ServerRepository.serversOf(id)` now resolves the exact source from `getAllSourceSubscriptions()`, then reads and sanitizes only that source's own cache. Builtin and custom subscriptions are handled by ID; local tunnels remain separate.
- Apktool rebuild, helper DEX injection, signing with retained Stage 2 key, `apksigner verify`, package/version checks passed.
- APK: `VFU-3.2.0-stage11-subscription-pool-fix.apk`; package `com.vlessforu.vpn.custom`; label `VFU`; versionCode `320`; versionName `3.2.0`.
- APK size: 44,832,201 bytes. SHA-256: `ae6f64d518147b97dddab86427ea74e2be941eee429778c8521d34e62bff06e5`.
- Android 15 emulator launch smoke passed: launcher activity started and app process `com.vlessforu.vpn.custom` appeared; no `VerifyError`, `FATAL EXCEPTION`, or activity-start failure markers in runtime log.
- This is BUILT + SIGNED + LAUNCH. Actual multi-subscription behaviour, whitelist scan source counts, row-toggle interaction, and per-source server display still require confirmation on the user's Xiaomi Android 16 device.


## Stage 12 exact source-view and live mode-filter fix (2027-01-01)
- User-tested Stage 11 and reported: selecting a subscription row can visually associate servers from other subscriptions with the selected source; in WHITE mode, enabling builtin alongside other enabled subscriptions still results in builtin-only scanning. User confirmed the smaller subscription-selection issue from Stage 11 appears improved; retain Stage 11 as the base.
- Static diagnosis:
  - Stage 5 `SubscriptionFilterStore.shouldInclude` read `cached_is_whitelist_mode` from MMKV. No matching writer exists in the original 2.2.0 `NetworkProbe.applyMode` path or the Stage 5 patch. The real mode is held in `NetworkProbe.get_whitelistMode()`. Thus source destination assignments could be evaluated against a stale/default BLACK mode while the UI/runtime was in WHITE mode.
  - Stage 11 `serversOf` enumerated a reconstructed source list before resolving the ID. Stage 12 simplifies this to a direct requested-ID lookup, with explicit builtin/local handling, and never consults active source or aggregate `_servers`.
- Added strict patcher `tools/vlessforu-build/stage12_source_and_mode_fix.py`.
- Stage 12 changes: (1) per-source server display resolves the exact requested subscription ID via `SubscriptionStore.get(id)`, builtin via `SubscriptionStore.builtin()`, local via `localServers()`; then loads and sanitizes only that source's cache; (2) whitelist/blacklist destination inclusion reads live `NetworkProbe.whitelistMode` StateFlow instead of stale MMKV cache.
- Patcher has fail-closed postflight assertions for source isolation and live mode filtering.
- Patcher commit: `3729034d182c8c7b077667178a91483b32c1a7e3`.
- Workflow updated to run Stage 12 after Stage 11, preserve Stage 11 behavior and retained signing key, and emit `VFU-3.2.0-stage12-source-mode-fix-test-apk`. Workflow commit: `a39506e2f1b680bbde9b93629541f79e5df639d1`.
- Build status at checkpoint: workflow expected to trigger on the workflow-file push. Await run result before claiming APK build/sign/launch or delivering a file.
- User-device acceptance remains pending. In particular, test selecting different subscription rows and verify their server lists remain source-local; then enable builtin + at least one other subscription and run WHITE scan; also test per-subscription destination assignments in both BLACK and WHITE.


### Stage 12 first CI attempt: packaging-path failure
- Run `53112900897` executed Stage 12 patcher successfully; all previous patch stages, helper compilation and Apktool rebuild passed.
- Signing step failed because several workflow commands still referenced the Stage 11 unsigned/signed APK filename after the build output had been renamed to Stage 12. The apksigner error was `Missing AndroidManifest.xml` because the stale path referred to a nonexistent/incorrect ZIP target. This is a workflow path mismatch, not a smali verifier failure.
- Corrected every remaining `stage11-subscription-pool-fix` path to `stage12-source-mode-fix` in the workflow. Correction commit: `ec87d3d1714f1689901278004cbea2dff39c88c6`.
- New push build is expected; do not deliver the partial Stage 12 artifact from failed run `53112900897`.


### Stage 12 CI path corrections
- The second attempt now uses consistent Stage 12 names for the unsigned APK, signed APK, verification input and artifact path (commit `ec87d3d1714f1689901278004cbea2dff39c88c6`).
- A further workflow audit found the emulator AVD creation name had changed to `vfu-stage12-smoke`, while its directory and launch arguments still retained `vfu-stage11-smoke`. Corrected all remaining AVD name/path references to `vfu-stage12-smoke` in commit `7e772e6f33935b29222cd81981201a5dc417bbcd`.
- The build from commit `ec87d3d1714f1689901278004cbea2dff39c88c6` may still complete APK signing but has a known emulator naming mismatch. The newest workflow run from `7e772e6f33935b29222cd81981201a5dc417bbcd` is the authoritative run for delivery.


### Stage 12 APK completed and verified (2027-01-01)
- Authoritative workflow run: `53113047757`, head commit `7e772e6f33935b29222cd81981201a5dc417bbcd`, conclusion `success`.
- Artifact: `VFU-3.2.0-stage12-source-mode-fix-test-apk`, artifact ID `18391280980`.
- APK: `VFU-3.2.0-stage12-source-mode-fix.apk`; 44,832,201 bytes; SHA-256 `6cad8d74182b376f09d0fd019942ffe6d3515d046b8018542cd86eb0b3468fb4`.
- Local verified path: `/mnt/data/VFU-3.2.0-stage12-source-mode-fix.apk`.
- Package/identity verified: `com.vlessforu.vpn.custom`, label `VFU`, versionCode 320, versionName 3.2.0, minSdk 26, targetSdk 35.
- Signature verified by apksigner: v2=true, v3=true, one signer.
- Stage 12 patch postflight passed: exact per-ID source list and live BLACK/WHITE assignment filtering.
- Android 15 emulator launch smoke passed: launcher activity and process observed; no fatal app exception or VerifyError. This is launch-only, not functional subscription testing.
- User-device acceptance remains pending. Test on Xiaomi Android 16: (1) tap subscription row and inspect its source list; (2) enable builtin and another subscription simultaneously, run WHITE scan and confirm both sources contribute; (3) test the same assignments in BLACK mode.


## Stage 13: isolated scan pool, passive subscription rows and source-local counts (2027-01-01)
- User reports Stage 12 did not resolve the builtin-dominance symptom. They also request that subscription cards no longer be tappable, and that each row's server count always represent only that source. User supplied an Android 16 crash frame in `libgojni.so`.
- Confirmed source-level causes:
  1. Stage 11 changed `MainViewModel.testPingAll(List)` to call `ServerRepository.getUsable()`. In the original repository, `getUsable()` joins `_own` (active subscription) with `_servers` (aggregate pool). This re-injects the active source into the subscription scan and can affect order/selection. Stage 13 now uses `rebuildScanPool()` then `getAllSubscriptionServers()` directly, which contains only enabled sources that pass the explicit per-subscription BLACK/WHITE assignment.
  2. Stage 12 `serversOf(id)` used `SubscriptionStore.get(id)`, which only searches `_subscriptions` and misses `_custom`. Stage 13 restores ID-based iteration over `getAllSourceSubscriptions()`, which covers published, custom and builtin sources, while retaining per-source cache sanitation.
  3. `SubscriptionsSheetKt$$ExternalSyntheticLambda0.invoke` still applied a clickable modifier to the subscription card. Stage 13 removes that click handler; the inline scan switch remains interactive.
  4. The row count used the aggregate active-source count (`f$9`) for the active row and stale `Subscription.serverCount` for other rows. Stage 13 always computes `serversOf(subscription.id).size`.
- Added strict patcher `tools/vlessforu-build/stage13_source_pool_and_passive_rows.py` with fail-closed checks for all four conditions. Patcher commits: `a3913a190de86d1871e340989d6e01d3b64e0adb`, `dcc7cad33fb86e976ff46ab69fc4077c0175237a`, `be68819fe5f3eda4d9a39a3da1abdec29b933510`.
- Workflow now runs Stage 13 after Stage 12 and emits `VFU-3.2.0-stage13-scan-source-ui-fix-test-apk`. Workflow commit: `66cba644eb03cc7fe952d5d57eec9d7beba764cd`.
- Native crash investigation: extracted arm64 `libgojni.so` from Stage 12 APK. It is a stripped Go 1.27.5 c-shared library embedding `github.com/xtls/xray-core` and `github.com/camerapw/x3core`. The ELF retains `.gopclntab`; Go symbolization maps offset `0x117fa38` to `runtime.timer_create` in `runtime/sys_linux_arm64.s:194`, at the return instruction after the Linux `timer_create` syscall. This establishes that the frame is in Go runtime timer setup, not an Android UI/Compose method. It does NOT identify the cause of the crash without signal/code, registers, complete backtrace, and tombstone memory map. No native-core code was modified based on this incomplete frame.
- Pending: Stage 13 patch execution, Apktool rebuild, signing, metadata verification, Android 15 launch smoke and artifact hash verification. User-device functional acceptance remains pending.


### Stage 13 first CI attempt and workflow-only correction
- Run `53126330192`: all prior patch stages and the Stage 13 patcher passed, including all fail-closed checks for explicit scan pool, passive subscription cards, source-local counts, and custom/builtin lookup.
- Workflow then failed at an optional diagnostic `cp` because the synthetic lambda filename contains a doubled dollar sign and the authored path was normalized incorrectly. The actual APK build steps were skipped; no APK was produced in this run.
- Replaced the fragile literal copy path with a `find -name 'SubscriptionsSheetKt*ExternalSyntheticLambda0.smali'` lookup. Workflow correction commit: `c4d28f142de8c82b89f8d7af90da2d25d55b33bd`.
- Await the new run. Do not deliver the Stage 13 artifact from failed run `53126330192`.


### Stage 13 APK completed and verified (2027-01-01)
- Authoritative build: workflow run `53126415429`, commit `c4d28f142de8c82b89f8d7af90da2d25d55b33bd`, conclusion `success`.
- Stage 13 patch execution and postflight passed. The build chain, Apktool rebuild, helper DEX injection, signing, package/version checks and Android 15 launcher smoke all passed.
- Artifact ID `18395319270`, name `VFU-3.2.0-stage13-scan-source-ui-fix-test-apk`.
- APK `VFU-3.2.0-stage13-scan-source-ui-fix.apk`, 44,832,201 bytes; package `com.vlessforu.vpn.custom`; label `VFU`; versionCode 320; versionName 3.2.0.
- APK SHA-256: `3aee50b63977d7a534f3e8c09733d67fa98785239fe974d90e8baa0769115721`. Local verified path: `/mnt/data/VFU-3.2.0-stage13-scan-source-ui-fix.apk`.
- CI Android 15 runtime launch smoke passed. Runtime log contains no `VerifyError` or `FATAL EXCEPTION` markers.
- User-device acceptance remains pending: confirm that tapping subscription rows no longer changes active source; each row shows only its own server count; WHITE scan with builtin + another enabled source includes both; BLACK assignments remain correct.
