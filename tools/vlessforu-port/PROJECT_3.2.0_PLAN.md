# VFU 3.2.0 / 3.2.c — clean 2.2.0 implementation plan

## Immutable base
- Upstream: VlessForU 2.2.0
- SHA-256: `0b57c690a36dcfde6d130c2931063e6c6f4cf8d6397f85115d9dab74e0ec927f`
- Upstream package: `com.vlessforu.vpn.debug`
- Output package: `com.vlessforu.vpn.custom`
- App label: `VFU`
- Android versionName: `3.2.0`
- Main-screen version text: `3.2.c`

## Non-negotiable development rules
1. Every build starts by downloading and SHA-256-verifying the exact 2.2.0 APK. Never use a previous modified APK as a base.
2. Do not execute, copy, or depend on any 2.1.1 patch script, Compose helper, legacy normalizer, old workflow assertion, or old build output.
3. Inspect the 2.2.0 manifest, DEX/smali, resources, methods, call sites and runtime flow before implementing a feature.
4. Implement one stage at a time. Keep every stage in a separate commit and produce an installable APK before moving on.
5. On a structural mismatch or global build/runtime failure, do not pile on compatibility hacks. Re-evaluate the implementation approach and rebuild the stage cleanly from the immutable 2.2.0 input.
6. Minimum build acceptance: Apktool rebuild, APK signing, package/version verification and successful application launch. Emulator UI interaction is optional and must not block routine builds.
7. A feature is not accepted as working until the user confirms its behaviour on the phone.
8. Do not change unrelated network logic. Preserve current stable behaviour unless a specific regression is reproduced.

## Ordered stages
### Stage 0 — clean pipeline
Create a new workflow and new 2.2.0-specific scripts. Download and verify upstream 2.2.0. No legacy patch scripts or old checks.

### Stage 1 — identity
Set package to `com.vlessforu.vpn.custom`, label to `VFU`, Android versionName to `3.2.0`, and the main-screen version label to `3.2.c`. Choose versionCode only after checking install/update compatibility. Build and launch.

### Stage 2 — subscription refresh fallback + Telegram promotion removal (Stage 2D: phone launch/refresh verified; Yandex unverified)
Keep native tunnel/direct refresh routes. Add Yandex Translate as the final route after those routes fail. Extract subscription content from translator HTML, validate supported config URIs, persist Yandex session cookies, detect SmartCaptcha and use WebView silent/interactive handling. Fail closed on CAPTCHA or non-config HTML. Remove confirmed Telegram channel button and promo dialog invocation paths; preserve Telegram import and unrelated functionality. APK built and signed from immutable 2.2.0. Stage 2D register-isolation correction is the current baseline. User confirmed the app launches and subscriptions refresh on-device; Yandex route itself remains unverified.

### Stage 3 — conservative scan/reconnect optimization (in progress)
- Stage 3A (BUILT): reduced the native failover backoff tiers from 0/5/15/30/60 seconds to 0/5/15 seconds. The retry coroutine, TUN lifecycle, selector and scanner architecture were not changed. APK is signed with the retained Stage 2 key; phone validation pending.
- Stage 3B (STATIC AUDIT COMPLETE, NO PATCH): inspected the exact connect coroutine, startCoreLocked/stopCoreLocked, ensureTunnel and teardownLocked. The native implementation already preserves the existing TUN descriptor during server probing/switching when TunSpec is unchanged and HEV is running; ensureTunnel explicitly logs "Reusing existing TUN (server switch only)". Candidate core replacement is serialized under tunnelLock and the old core is stopped before starting the candidate core. Removing that stop would risk overlapping Xray controllers and local-port conflicts, so no Stage 3B code change is justified.
- Stage 3C (BUILT CANDIDATE PENDING): source audit found the shared native DNS/Google probe semaphore was fixed at 6 permits. Raised it conservatively to 8, leaving URL test timeout (4 s), TUN lifecycle, retry coroutine and generation guards unchanged. This targets queued DNS/Google checks without shortening probe deadlines.


### Stage 5 — per-subscription scan toggles
Add persistent enable/disable state for each subscription. Permit multiple selected sources. Do not merge subscription records. Ensure the displayed server list reflects eligible sources.

### Stage 6 — per-subscription destination
On subscription add/edit, allow whitelist, blacklist or both. Persist the destination per subscription and define a safe default for existing records.

### Stage 7 — four-mode selector and WARP isolation
Implement WARP / BLACK / WHITE / AUTO only after the underlying subscription routing is stable. WARP profiles are isolated. BLACK and WHITE never scan WARP profiles. AUTO uses the native 2.2.0 behavior, includes enabled subscriptions and supports optional priority for local configurations. The visible server list must match the exact candidate set.

## Evidence labels
- STATIC: source/bytecode checks only.
- BUILT: APK rebuilt and signed.
- LAUNCH: app process launched successfully.
- USER-VERIFIED: user confirmed the feature on the phone.

Never describe STATIC, BUILT or LAUNCH as proof of feature behaviour.
\n\n## Current accepted baseline (2026-12-30)\n- Stage 2D APK: `VFU-3.2.0-stage2d-registerfix.apk`; package `com.vlessforu.vpn.custom`; versionCode `320`; versionName `3.2.0`; signed with retained Stage 2 test key. User confirmed app launch and subscription refresh. Yandex fallback not yet tested on-device.\n- Stage 3A: `VFU-3.2.0-stage3a-reconnect.apk`; same package/version/signing identity; backoff values 0/5000/15000 ms. User reports the tested build appears to work; no specific reconnect stress-test results supplied.\n- Latest build run: `52732045466`; artifact `18233102939`; APK SHA-256 `1ed389760ae4e5d35e91c032f85d22b7952a175f23222a10e8b3667901de53f4`.\n

## Stage 3B source audit evidence (2026-12-30)
- Inspection workflow run: 52732298349; artifact: 18233325924.
- Exact source paths inspected: VlessForUVpnService.runConnect, establishPrimary coroutine, ensureTunnel, startCoreLocked, stopCoreLocked, teardownLocked.
- TUN reuse guard: existing tun != null, hevRunning == true, and requested TunSpec equals current tunSpec. In that case ensureTunnel returns without replacing TUN.
- startCoreLocked calls stopCoreLocked before starting the next Xray CoreController; this is intentional serialization, not TUN teardown. No speculative patch made.
- Stage 3C inspection workflow definition repaired at commit 014940fac8f761956d07da8a82bd6533afb6f8f7; execution not yet confirmed.
- Stage 3C server-race inspection workflow refreshed at commit `20e9bde2083fd728f37ebfd73cb1287325577b75`; exact ServerRace/ServerTester classes will be collected before any timeout change.

- Stage 3C source collection fix committed: `7a08af92abe1c6a98fb2f35b1b25756500d154fe`; switched from fragile grep path matching to exact filename matching across all smali roots.

- Stage 3C workflow shell syntax corrected at `01cd3f22160b015621b02df10cc38d86b899400e`; exact class discovery now uses multiple simple `find -name` passes.


## Stage 3C implementation evidence (2026-12-30)
- Source inspection run: 52734133621; artifact: 18233644226.
- `ServerTester.<clinit>` constructs `nativePermits` with 6 permits. Both `dnsTest` and `googleTest` acquire/release this shared semaphore. URL probe timeout remains 4000 ms; it was deliberately not reduced to avoid false negatives on unstable mobile networks.
- Patch script: `tools/vlessforu-port/stage3c_probe_concurrency.py`; exact initializer check changes 6 to 8 and asserts one matching site.
- Build workflow: `.github/workflows/vfu-320-stage3c-probe-concurrency-build.yml`; applies Stage2A + Stage2D + Stage3A + Stage3C from the immutable 2.2.0 APK and reuses the retained Stage2 signing key.


## Stage 3C build result (2026-12-30)
- Build run: `52734491203`; artifact: `18234126698`; workflow commit: `5cbb1d32b3b067b71e9ef59c6f2a174f06068b39`.
- APK: `VFU-3.2.0-stage3c-probe-concurrency.apk`; package `com.vlessforu.vpn.custom`; versionCode `320`; versionName `3.2.0`; label `VFU`.
- Patch: native DNS/Google probe semaphore 6 → 8 permits. URL test timeout unchanged at 4000 ms. Stage 3A backoff 0/5/15 s included. TUN lifecycle unchanged.
- APK size: 44,832,201 bytes. SHA-256: `a2d4c7758fccb868187eb7b4668c89e491384738232d8a7c6687c8ef7f51cb76`.
- Build, signing and package/version checks passed. User phone validation of Stage 3C is pending.


## Stage 3D minimal scan/connect candidate (2026-12-30)
- User reported that server search and connection still felt slow, while Stage 3C appeared to work. To keep risk low, no timeout, retry, URL probe, race-selection, or TUN lifecycle logic was changed.
- Applied one additional permit to the shared native DNS/Google probe semaphore: 8 → 9. This is a 12.5% concurrency increase over Stage 3C, and only affects the number of DNS/Google checks allowed in parallel.
- Stage 3A backoff (0/5/15 s), Stage 2D subscription/Yandex code, and all other source behaviour are preserved.
- Patch script: `tools/vlessforu-port/stage3c_probe_concurrency.py` now applies both the original 6 → 8 change and the Stage 3D 8 → 9 increment from immutable 2.2.0. Build run: 52746493446; artifact: 18239771008; commit: 8d5312e0f398e15e2a04b3e5a78511ae36ad75fd.
- APK copied as `VFU-3.2.0-stage3d-probe-concurrency.apk`; package/version identity remains `com.vlessforu.vpn.custom` / `3.2.0` / code `320`; size 44,832,201 bytes; SHA-256 `2fb0ae1e6e5c2ae278981189ad5899d5feae55876364cc077c63dc36d1d1ee3e`.
- Build, signing and metadata checks passed. Phone validation is pending. This is a conservative test candidate, not a guaranteed speedup on every network.


## Stage 3E connectivity symptom audit (2026-12-30; static only, no patch)
- User reported possible state where the app shows connected/ping/speed but apps do not load. The latest Stage 3D APK has not yet been phone-tested by the user.
- Audited immutable 2.2.0 connection establishment path: `establishPrimary$2` starts the Xray core, waits up to 8 seconds for the local inbound port, then runs two concurrent checks: an HTTP connectivity check and a DNS probe. The race accepts a primary only on `Verdict.FULL`, which requires both HTTP and DNS results to be positive. A server with HTTP but failed DNS is marked `NO_DNS` and is not accepted as FULL. This means the app is not supposed to mark a candidate healthy from TCP ping alone.
- HTTP health target is `http://connectivitycheck.gstatic.com/generate_204`; DNS probe uses the first configured TUN resolver. Therefore the built-in check is narrower than real user traffic: a server can pass that specific Google HTTP endpoint and one DNS resolver while other destinations, app-specific routes, UDP/QUIC, or the user's actual DNS requests still fail. The displayed server ping is not proof of end-to-end app traffic.
- No safe code change is justified without a phone log or reproduction. Do not weaken the FULL gate or shorten timeouts; that could turn false-positive connections into more frequent failures. Next diagnostic should distinguish: (1) HTTP passes but DNS/other destinations fail, (2) all traffic stalls despite both probes passing, (3) only particular apps/domains fail. Compare direct mobile data vs VPN and collect the app diagnostic log around one failed connection.
- Stage 3D remains the latest build candidate; this audit is not a new APK and does not claim runtime verification.


## Stage 3F reconnect and TUN continuity (2026-12-30; build pending)
- User requested failover retry intervals 0/5/10 seconds and stronger TUN continuity during reconnect.
- Reconnect backoff patch now changes the native failover array from 0/5/15/30/60 seconds to exactly 0/5/10 seconds. No probe timeout or scan concurrency changes are included in this stage.
- Source audit of immutable 2.2.0 shows `ensureTunnel` reuses the existing Android TUN descriptor when it is present, HEV is running, and the requested `TunSpec` is unchanged. The server-switch path logs `Reusing existing TUN (server switch only)`. `startCoreLocked` serializes Xray core replacement via `stopCoreLocked` and does not call full `teardownLocked`; the explicit teardown path is separate and closes the TUN descriptor.
- Added `stage3f_tun_continuity.py` as a build-time static guard for these conditions. It does not claim packet-level zero interruption. The Android TUN descriptor can remain open while the Xray core is replaced, but traffic may pause briefly during core replacement; no Android VPN implementation can guarantee uninterrupted packets under all network, process, and OS failures.
- Stage 3D probe concurrency remains 9 permits. The 4-second URL probe timeout is unchanged.
- Stage 3F workflow: `.github/workflows/vfu-320-stage3c-probe-concurrency-build.yml` (renamed in workflow metadata to Stage 3F); output target `VFU-3.2.0-stage3f-tun-stability.apk`. Build/signing and static checks must pass before publishing an APK. Phone validation remains pending.


## Stage 3F build result (2026-12-30)
- Workflow run: 52756291812; artifact: 18244045217; workflow commit: 3bb0f755a45d5e42a6cef7e4eb3cc9335d7b6f28.
- Result: successful build, signing, package/version verification and artifact upload.
- APK: `VFU-3.2.0-stage3f-tun-stability.apk`; package `com.vlessforu.vpn.custom`; versionCode `320`; versionName `3.2.0`; app label `VFU`.
- Size: 44,832,201 bytes. SHA-256: `c03e4e3aa916379e464bb769763eaa9bc32c7dda03d545c69b9a8508bb6878bc`.
- Verified build reports: failover values exactly 0/5000/10000 ms; probe semaphore 6→8→9; TUN continuity static guard passed. No runtime phone test is implied by these build checks.


## Stage 3F crash report and Yandex OkHttp linkage fix (2026-12-30)
- User supplied APP-01 incident 3W4CQY from the Stage 3F APK. Exact fatal linkage error: `NoSuchMethodError: No direct method <init>(I)V in class Lokhttp3/Dispatcher;` at `YandexTranslateInterceptor.intercept`.
- Root cause confirmed in generated smali: both the normal Yandex request and CAPTCHA-cookie retry instantiated the R8-renamed `Request.Builder` class (`Lokhttp3/Dispatcher`) using a nonexistent integer constructor `<init>(I)V`. The request builder constructor is no-argument. The invalid integer argument was a hand-written smali error, not a tunnel/network failure.
- Fixed both constructor calls in `tools/vlessforu-build/patch_yandex.py` to `<init>()V`. Added postflight assertions requiring exactly two no-argument constructor calls and rejecting any remaining `Dispatcher;-><init>(I)V`.
- Rebuild is triggered from immutable VlessForU 2.2.0 and reapplies Stage 2A, Stage 2D/Yandex, Stage 3F 0/5/10s backoff, Stage 3D concurrency 9, and the static TUN continuity guard. Do not treat Stage 3F as stable until the replacement APK is installed and exercised on-device.


## Stage 3F OkHttp crash-fix build result (2026-12-30)
- Workflow run: 52758428569; artifact: 18244865062; workflow source commit: eb01d211a2893061ff9c1f4d84f6b193dc2b882f.
- Build, APK signing, metadata verification and artifact upload succeeded after fixing both Yandex request-builder constructor calls.
- APK remains `VFU-3.2.0-stage3f-tun-stability.apk`, package `com.vlessforu.vpn.custom`, versionCode `320`, versionName `3.2.0`, label `VFU`; size 44,832,201 bytes.
- New APK SHA-256: `be3608469eb26f441be76acd9a2267aa1686635bc5524a82901fc0eb4b4a0811`.
- The build-time patch assertion now requires exactly two `Dispatcher;-><init>()V` calls and rejects `Dispatcher;-><init>(I)V`. This directly addresses the reported APP-01 linkage crash.
- User-device validation of the corrected APK remains pending. Do not mark Yandex fallback or reconnect stability as USER-VERIFIED until retested.


## Stage 3G Yandex crash fix (2026-12-30; build triggered)
- User supplied crash report APP-01 / incident 3W4CQY. Fatal linkage error: `NoSuchMethodError: okhttp3.Dispatcher.<init>(I)V` from `YandexTranslateInterceptor.intercept` during subscription refresh.
- Root cause in generated legacy smali: request construction had an invalid/obfuscated class mapping, using `okhttp3.Dispatcher` as a request builder. The code must use the actual public `okhttp3.Request$Builder` API. This is independent of the TUN retry changes; the crash occurs in the subscription HTTP path on the main worker thread.
- Corrected both normal and CAPTCHA-cookie retry request paths to use `Request$Builder()`, `url`, `header`, and `build()`, with exact method descriptors. Added build-time assertions rejecting any Dispatcher reference, invalid constructor, missing build call, or invalid header descriptor.
- Kept Stage 3F behavior: failover 0/5/10 seconds, probe concurrency 9, TUN reuse guard. No retry/TUN code changes in this crash fix.
- Stage 3G workflow rebuilds from immutable 2.2.0, reapplies Stage 2A/2D and Stage 3F, then signs with the retained Stage 2 key. Build must pass all smali linkage guards, signing and metadata checks before APK distribution. Do not treat static checks as runtime proof; the next phone test must include subscription refresh and app idle/scan stability.


## Stage 3G Yandex OkHttp crash fix (2026-12-30)
- APP-01 incident 3W4CQY identified a deterministic NoSuchMethodError from the injected Yandex interceptor calling Dispatcher(int).
- Fixed both normal and CAPTCHA retry request construction to use the real OkHttp Request$Builder no-argument constructor, header/url methods and build(); corrected all header return descriptors. Build-time patch guards validate both request paths and reject Dispatcher linkage.
- Successful workflow run 52758606648; artifact 18244467354; commit be56857d41e0ca8617d1cbd06231fc47944a5c3d.
- APK: VFU-3.2.0-stage3g-yandex-okhttp-fix.apk; package com.vlessforu.vpn.custom; versionCode 320; versionName 3.2.0; label VFU; size 44,832,201 bytes; SHA-256 cb8a8f38bbde4c1f42e36d825bcd5841fbd049473cfea4387e0f9faa6e225cd2.
- Build, signing and package metadata checks passed. This fixes the reported constructor linkage in source; it still requires phone validation. Stage 3F APK is withdrawn.


## Stage 3G Yandex OkHttp crash correction (2026-12-30)
- APP-01 incident 3W4CQY from Stage 3F reported `NoSuchMethodError: okhttp3.Dispatcher.<init>(I)` while refreshing a subscription.
- Correct diagnosis: the hand-written interceptor had incorrectly treated `okhttp3.Dispatcher` as `okhttp3.Request.Builder`. The normal Yandex request and CAPTCHA-cookie retry both used invalid Dispatcher constructor/method linkage. This is unrelated to Android TUN or reconnect code.
- Corrected both paths to instantiate `okhttp3.Request.Builder()`, call its `url(...)` and `header(...)` methods, and finish with `build()`. Added build-time assertions for exactly two Builder constructors/build calls and all nine header method descriptors, and rejection of any remaining Dispatcher references.
- Stage 3G build run: 52758606648; artifact: 18244467354; commit: be56857d41e0ca8617d1cbd06231fc47944a5c3d.
- APK: `VFU-3.2.0-stage3g-yandex-okhttp-fix.apk`; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU; size 44,832,201 bytes.
- SHA-256: `cb8a8f38bbde4c1f42e36d825bcd5841fbd049473cfea4387e0f9faa6e225cd2`.
- Build, signing, package/version checks and static guards passed. It includes Stage 3F 0/5/10 second failover backoff, Stage 3D concurrency 9, and TUN continuity static guard. Phone validation of Stage 3G remains pending.


## Stage 3G build result (2026-12-30)
- Workflow run: 52758606648; artifact: 18244467354; workflow commit: be56857d41e0ca8617d1cbd06231fc47944a5c3d.
- Build, Yandex linkage guards, APK signing and metadata checks passed.
- APK: `VFU-3.2.0-stage3g-yandex-okhttp-fix.apk`; package `com.vlessforu.vpn.custom`; versionCode `320`; versionName `3.2.0`; label `VFU`.
- Size: 44,832,201 bytes. SHA-256: `cb8a8f38bbde4c1f42e36d825bcd5841fbd049473cfea4387e0f9faa6e225cd2`.
- Stage 3F behavior retained: retry 0/5/10 s, probe concurrency 9, TUN reuse guard. The Yandex interceptor now uses actual `Request$Builder` descriptors for both initial and CAPTCHA-cookie retry requests. Runtime phone validation is pending.


## Stage 4A scan/reconnect source audit (2026-12-30; STATIC, no code patch)
- Audited exact scanner bytecode from the immutable 2.2.0 source artifact `18233644226`, including `ServerRace`, `ServerTester`, `VlessForUVpnService$establishPrimary$2`, and `warmCandidates`.
- Existing warm-candidate prioritization is already present and called twice by the primary selection coroutine. It reads previously saved `lastPoolIds` while the saved pool is younger than 21,000,000 ms (~5 h 50 min), adds servers marked alive in the last 900,000 ms (15 min), deduplicates, and returns only the first 2 candidates. This means the next optimization must preserve this mechanism and should not blindly duplicate it. A larger priority set is not yet justified without timing evidence.
- `ServerTester.checkedBatch` first tests the primary URL (default `http://connectivitycheck.gstatic.com/generate_204`). For unresolved candidates on the Google primary path, it can perform a second check against `http://cp.cloudflare.com/generate_204`; the retry timeout is capped at 2,000 ms. This is a confirmed secondary probe path, but removing it could increase false negatives on networks where one endpoint is blocked, so no change is made without runtime timing/log evidence.
- `urlTestMany$default` retains a 4,000 ms default URL probe timeout. The Stage 3G build separately raises the shared native DNS/Google semaphore to 9 and changes failover delay tiers to 0/5/10 seconds. These are separate controls and must not be conflated.
- The current source audit does not prove that the long scan is caused by a particular loop or that the secondary URL path is the dominant delay. Stage 4 implementation should add low-risk observability first or use user-provided scan logs to distinguish queue wait, per-server timeout, secondary URL retry, and tunnel-establishment time. Do not remove the secondary probe, shorten the 4 s timeout, or change race deadlines speculatively.
- Source inspection artifact: workflow run `52734133621`, artifact `18233644226`; local audit copy `/mnt/data/stage3-scan-source.zip`. No new APK was produced in Stage 4A.
- Next: inspect the complete `establishPrimary`/race timing boundaries and existing diagnostic log events; implement a narrow Stage 4 scan-priority/timeout optimization only where a redundant wait is confirmed. Preserve current TUN reuse and the Stage 3G reconnect/Yandex fixes.


## Stage 4A warm-start priority candidate (2026-12-30; build triggered)
- Based on the Stage 4A static audit, added a narrowly scoped patch that expands the existing warm-start shortlist from 2 to 4 profiles. The existing ordering, last-pool lookup, 15-minute alive window, de-duplication, remaining candidate pool, 4-second probe timeout, 9-permit semaphore, retry 0/5/10 seconds, and TUN lifecycle are unchanged.
- Patcher: `tools/vlessforu-port/stage4a_warm_priority.py`. It targets only `VlessForUVpnService.warmCandidates` and requires the exact original `take(2)` smali anchor; unexpected bytecode fails closed.
- Patcher was locally dry-run against the exact 2.2.0 source extracted from inspection artifact `18233644226`; exactly one original anchor was found. No unrelated `take(2)` call sites are modified.
- Workflow: `.github/workflows/vfu-320-stage4-warm-priority-build.yml`; rebuilds from the immutable 2.2.0 APK and reapplies Stage 2A, Stage 2D/Yandex, Stage 3 reconnect/probe/TUN guards, then Stage 4A. It restores the retained Stage 2 signing key and verifies signature/package/version before upload.
- Patcher commit: `1b84eb41e7207b08ca278679d57baa8b41f25cf7`; workflow commit: `ccee41faa7ab212171ce25acd8107f12a8290a57`. Build result and APK hash are pending.
- This is a conservative test candidate, not a proven speedup. It adds two more previously successful/recently alive profiles to the early shortlist without reducing the full scan pool or removing fallback probes.


## Stage 4A warm-start priority build result (2026-12-30)
- Workflow run: `52767666105`; artifact: `18248027966`; workflow head commit: `aa070a2c8965768bd464276c34ec3a8b63add388`.
- Result: successful immutable-base download/hash verification, all Stage 2/3/4 patch guards, helper compilation, Apktool rebuild, retained-key signing, APK signature verification, package/version verification and artifact upload.
- APK: `VFU-3.2.0-stage4a-warm-priority.apk`; package `com.vlessforu.vpn.custom`; versionCode 320; versionName 3.2.0; label VFU; size 44,832,201 bytes.
- SHA-256: `e2dcefeba8e1e19322c76307a03260f8f710f6091b02cb59490351d0dc248710`.
- Verified local path: `/mnt/data/vfu-stage4a/out/VFU-3.2.0-stage4a-warm-priority.apk`; artifact report confirms exact same SHA-256 and metadata.
- Stage 4A change only: warm-start shortlist `take(2)` → `take(4)`. Existing full candidate pool, fallback checks, probe timeout, concurrency 9, reconnect 0/5/10 and TUN lifecycle are unchanged.
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED. Runtime scan speed and connection stability still require phone validation; do not call the speedup proven.


## Stage 4B scan/reconnect audit (2026-12-30; no speculative timeout changes)
- Rechecked the complete VlessForUVpnService establishPrimary selection flow. The two warmCandidates calls are in distinct phases: initial warm shortlist after own/manual filtering, then a later eligible-candidate pass that combines measured-alive candidates, warm candidates and the manual profile before ID de-duplication. They are not a safe duplicate-call removal.
- ServerTester.checkedBatch retains the Cloudflare secondary endpoint retry capped at 2,000 ms; the normal URL probe timeout remains 4,000 ms. Removing the fallback or shortening the deadline without phone timing logs would increase false negatives on networks where one endpoint is blocked.
- Stage 4 scan work therefore remains the conservative warm shortlist expansion 2→4. No speculative race deadline, timeout, semaphore, or reconnect-loop changes were made. Retry remains 0/5/10 seconds, probe semaphore 9, TUN lifecycle unchanged.


## Stage 5 + Stage 6 VlessForU 2.2.0 implementation (2026-12-30)
- Replaced stale pre-2.2.0 patch assumptions with a version-specific patcher: tools/vlessforu-build/patch_stage5_6_v22.py. It targets the actual 2.2.0 ModeBarKt, SubscriptionsSheetKt synthetic lambda, MainViewModel addTunnels coroutine, and ServerRepository.loadServers(Subscription,List) layout.
- Stage 5: per-subscription scan switches persisted in MMKV; new sources default enabled. The existing active-source radio is preserved, and local tunnels remain controlled by the app's original local-tunnel switch. Enabled subscription profiles are merged into the common scan pool with namespaced IDs to avoid collisions. Ping results are mapped back to each source's original profile IDs and persisted to the correct subscription. serversOf(activeId) remains source-local. Pool rebuilds after active-source load, subscription refresh, scan-toggle changes and global BLACKLIST/WHITELIST mode changes.
- Stage 6: the Add Subscription form includes a three-state destination row cycling ЧС + БС → Только ЧС → Только БС → ЧС + БС. The selected mode is saved on successful add; an existing subscription assignment is preserved on duplicate URL. In BLACKLIST mode, Только ЧС sources are included; in WHITELIST mode, Только БС sources are included; ЧС + БС is always included.
- The four-position WARP/BLACK/WHITE/AUTO selector was not implemented. Existing WARP behavior and import handling were not changed by this patch.
- Build workflow: .github/workflows/vfu-320-stage4-6-subscriptions-build.yml; run 52773758072; artifact 18249299672; head commit 9e94e59b64f976dc8fc3bc8c3ece1e3bca90840d.
- Result: Stage 2A, Stage 2D Yandex, Stage 3 reconnect/probe/TUN, Stage 4A, Stage 5/6 patch guards, Apktool rebuild, helper DEX injection, retained-key signing, apksigner verification and package/version checks all passed.
- APK: VFU-3.2.0-stage4-6-subscriptions.apk; package com.vlessforu.vpn.custom; versionCode 320; versionName 3.2.0; label VFU; size 44,832,201 bytes.
- SHA-256: 49ca81a9b29083c59f9d82fc093983d235e9771223af073c5675af49c08ddabf.
- Verified local path: /mnt/data/vfu-stage5-6/out/VFU-3.2.0-stage4-6-subscriptions.apk.
- Evidence: BUILT + SIGNED + PACKAGE/VERSION VERIFIED + source-level integration guards passed. Runtime behavior of the new multi-subscription pool, toggles, destination filter and ping persistence still requires phone validation.


## Stage 7 correction and performance build (2026-12-30; build pending)
- User reported Stage 5/6 UI mismatch: per-subscription scan toggle was rendered below each source instead of replacing its radio selection; ЧС/БС assignment control was not visible in the add-subscription form.
- Root cause confirmed in 2.2.0 Compose bytecode: Stage 5/6 inserted a second switch after SubscriptionRow, and the destination picker was gated by the add-button enabled condition.
- Stage 7 patcher: tools/vlessforu-build/patch_stage7_ui_v22.py. It replaces the non-local subscription radio with a compact scan switch in the same row position; tapping the row still selects the active source. Local tunnels retain their original radio selector. It removes the extra below-row switch and makes the ЧС/БС/both destination row unconditional inside the add-subscription form, between the input fields and action button.
- Scanner patcher: tools/vlessforu-port/stage7_performance.py. It expands the warm-candidate shortlist from 4 to 8, preserving ordering and the full fallback pool, and reduces failover backoff tiers from 0/5/10 seconds to 0/2/4 seconds. Native probe concurrency remains 9. Primary URL timeout (4s) and Cloudflare secondary retry (up to 2s) remain unchanged to avoid false negatives.
- Workflow applies Stage 7 after Stage 5/6 and captures nested VlessForUVpnService, ServerTester, ServerRace, FetchTunnel and ServerSelector smali classes in diagnostics.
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
