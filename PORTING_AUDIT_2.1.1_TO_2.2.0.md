# VlessForU 2.1.1 → 2.2.0 porting audit

Date: 2026-12-29

## Immutable upstream inputs

| Release | APK size | SHA-256 | package | versionCode | versionName | minSdk / targetSdk | compileSdk |
|---|---:|---|---|---:|---|---|---:|
| 2.1.1 | 44,422,114 bytes | `9df55d5cffb640c78e2d80e2d13c302426daa0593df4cf08b330bf3e97174f7d` | `com.vlessforu.vpn.debug` | 211 | 2.1.1 | 26 / 35 | 37 |
| 2.2.0 | 44,645,590 bytes | `0b57c690a36dcfde6d130c2931063e6c6f4cf8d6397f85115d9dab74e0ec927f` | `com.vlessforu.vpn.debug` | 221 | 2.2.0 | 26 / 35 | 37 |

Both releases declare `FOREGROUND_SERVICE_SPECIAL_USE`, the VPN service uses `foregroundServiceType="specialUse"`, and the native library set is unchanged across arm64-v8a, armeabi-v7a and x86_64.

JADX inventory: 210 project Java source files in 2.1.1, 260 in 2.2.0 (approximately 80 added and 30 no longer present by JADX path). JADX reports 126 decompilation errors on 2.2.0; Apktool decoding completed. Use smali as the authoritative source where JADX output is incomplete.

## 2.2.0 functionality already supplied upstream

Confirmed in the release notes and visible in the decompiled package:

- Built-in Cloudflare WARP enrollment/generation, configuration synchronization and background setup (`warp/WarpGenerator`, `WarpSync`, `WarpSetupWorker`).
- `WarpConfig` builds an AmneziaWG-style WARP config and recognises WireGuard/AmneziaWG protocol profiles for WARP identity matching. This is not yet proof that arbitrary external `.conf` files can be imported as general AmneziaWG tunnels.
- Refresh-all subscriptions action.
- Own-server priority independent of ping, with subscription servers available as fallback / Google-Gemini route.
- Reworked server measurement and selection; new `ServerRace` and Google region verification.
- Custom DNS, DoH and Fake DNS (`DnsSettings`, `Prefs`).
- Route script parser/resolver (`RouteScript`).
- Network monitor and URL test can be hidden from the main screen.
- Updated first-run flow; restart prompt after initial setup removed.
- VLESS/Trojan import fixes, update-check fixes and file-based diagnostics.

Do not reimplement these upstream features unless a reproducible 2.2.0 defect is demonstrated.

## Patch inventory from the 2.1.1 work

Status meanings:
- **User-observed**: the user personally reported the behaviour on a test APK.
- **CI-only**: code passed patch/build/signing/decode or emulator launch checks; this does not establish real-device behaviour.
- **Unverified**: no reliable end-to-end confirmation.
- **Superseded**: 2.2.0 now has an upstream implementation.
- **Deferred**: explicitly out of current scope.

### 1. Selector / buttons

- The user-observed checkpoint had blank labels and independently tappable areas. The user reported that they responded, but after repeated switching BLACK/WHITE/AUTO mapping could drift and WHITE behaved incorrectly.
- Labelled selector attempts later caused non-responsive controls and runtime/Compose linkage failures. The most recent APK was reported by the user as having non-working buttons.
- `patch_four_mode_selector.py` implemented a cycling single-control design. Do not reuse.
- `patch_original_four_mode_selector.py` and the Compose helper/ABI normalizer implemented the later four-position design and its labels. **Deferred by explicit user instruction.**
- Keep the known original callback/interaction path as historical reference only. Do not transplant the selector patch into 2.2.0 in this phase.

### 2. App identity and build metadata

- Rename package from `com.vlessforu.vpn.debug` to `com.vlessforu.vpn.custom` for side-by-side installation.
- Launcher label `VFU`.
- Fixed custom metadata: visible UI version `3.1.c`, Android `versionName=3.1.1`, `versionCode=311`.
- The old manifest patch also ensured the Android special-use foreground service declaration. 2.2.0 already has the permission and service type, so only verify; do not duplicate or rewrite it unnecessarily.
- **CI-only / reusable candidate**. Reapply to 2.2.0 only after checking all authorities, resources and update-manager paths.

### 3. Refresh and built-in subscription

- `patch_refresh_all.py`: sequential refresh-all action using the app's existing coroutine, intended to preserve the active subscription.
- `patch_welcome_refresh_builtin.py` and `patch_main_refresh_all.py`: keep first-run welcome refresh pointed at the canonical built-in feed and preserve the welcome dialog's completion/error state.
- `patch_builtin_url.py`: restore the canonical built-in feed URL if the persisted URL is blank.
- `patch_yandex.py` + `YandexCaptchaWebView.java`: add a last-resort Yandex Translate route and CAPTCHA-cookie WebView retry.
- Build-time/static checks existed; real-world Yandex fallback and subscription refresh were not established as reliable on the user's network.
- **Refresh-all is superseded by 2.2.0 native behaviour.** Welcome/feed and Yandex changes remain unverified and must not be ported automatically.

### 4. Scan-all / subscription aggregation

- Earlier patchers built a merged pool from built-in, local, published and custom subscription sources, used source-tagged profile IDs and attempted to fan ping results back into the original source stores.
- Later patchers replaced the synthetic aggregate row with persistent per-subscription scan-enabled switches.
- Related files: `patch_scan_all.py`, `patch_scan_coordinator.py`, `patch_subscription_pool.py`, `patch_all_servers_semantics.py`, `patch_virtual_all_servers.py`, `patch_subscription_scan_toggles.py`, `patch_selector_lte_filter.py`, `patch_subscription_scenario_picker.py`.
- This area had extensive static assertions but no reliable end-to-end confirmation on the user's phone. The user also explicitly said not to alter the scanner's core logic and later said the existing virtual “Все серверы” behaviour should be left alone.
- **Do not port this scanner architecture.** 2.2.0's repository and selection code have changed substantially.

### 5. WARP and local tunnels

- Old patchers added a custom WARP/VPN mode, separate WARP profile storage, WARP-specific pool selection, local-file profile handling, WARP delete UI and ping-sort handling.
- Related files: `patch_warp_mode.py`, `patch_warp_ui_controls.py`, `patch_separate_warp_store.py`, `patch_local_tunnels_delete.py`, `patch_local_tunnel_delete_button.py`.
- These changes were not established as a reliable end-to-end user-tested feature set.
- **Do not port the old WARP implementation as-is.** 2.2.0 now has native `WarpGenerator`, `WarpSync`, `WarpConfig` and `WarpSetupWorker`. First inspect the native flow and decide whether any missing import/management behaviour remains.

### 6. Reconnect / network resilience

- `patch_stability.py`: shortened failover backoff from 0/5/15/30/60 seconds to 0/5/15 seconds.
- `patch_network_gate.py`: avoid bypassing reconnect backoff while the network is OFFLINE; still allow LIMITED/RESTRICTED_LTE retry handling.
- `patch_reconnect.py`: avoid tearing down the live TUN before the next candidate owns the transition.
- `patch_watchdog_hysteresis.py`: require multiple consecutive failures / failures within a sample window before marking a connection unhealthy.
- `patch_runtime_stability.py`: remove a hard-reset recovery path and duplicate scan-result fan-out.
- These were mostly structural/static checks, not proven by sustained real-network tests. The 2.2.0 VPN service and failover implementation has materially changed.
- **Do not transplant wholesale.** Reproduce only a specific observed defect against 2.2.0 and patch its new call path.

### 7. UI cleanup and extra controls

- `patch_ui_features.py`: disable Telegram promotional UI, set custom version strings, and historically inserted the synthetic all-servers row.
- `patch_subscription_ui_cleanup.py`: remove a global scan master switch and active-source radio, leaving per-source switches.
- `patch_selector_lte_filter.py`: source-aware LTE preference for built-in subscription in whitelist mode.
- These were not user-confirmed end-to-end; the synthetic aggregate/scanner parts are excluded. Telegram-promo removal is optional and should only be retained if explicitly requested.

## 2.2.0 structural compatibility findings

- Package identity and the core VPN service class remain recognisable.
- `ModeBarKt.ModeBar` and the stock `ModeToggleSwitch` still exist, so the original mode control remains discoverable; do not rely on old generated-lambda numbers or register positions.
- `ServerRepository` has new state and a changed implementation, including own/local source flows.
- 2.2.0 adds `ServerRace` and removes the old `ServerSelector` JADX path.
- 2.2.0 adds a complete `warp` package; old custom WARP storage/selector assumptions overlap with native code.
- New route/DNS/Google-region logic is present.
- The Compose/runtime ABI and synthetic class mapping must be re-read from 2.2.0 itself. Never copy old smali register numbers or generated class names blindly.

## Known failure modes from the 2.1.1 selector experiments

Do not carry over the injected Compose helper or its ABI normalizer as a generic solution. The 2.1.1/host Compose runtime mismatch produced:
- `NoSuchFieldError` for stripped `Modifier.Companion` singleton fields.
- `NoClassDefFoundError` for `androidx.compose.foundation.BackgroundKt`.
- `VerifyError` in the injected `ModeHitArea` callback.
- `NoSuchFieldError` for `TextAlign.Companion` during `FourModeSwitchContent`.
- Multiple Apktool/Smali failures from invalid register encodings, invoke ranges and malformed generated instructions.

Some later CI failures were in emulator navigation/onboarding automation rather than the APK build itself. A green build or successful launch did not prove that the selector's taps selected the correct mode. The user ultimately reported the current buttons as non-working. On 2.2.0, start from stock Compose code and only add the minimum approved UI change after checking the new runtime's exact DEX ABI.

## Safe next-step boundary

Start from the exact pinned 2.2.0 APK. Keep it untouched as the immutable upstream input. First apply only the side-by-side identity/version patch after its preconditions are checked. Do not change scanning, reconnect policy, WARP internals, subscription storage, or the mode selector without separate approval and a version-specific test. Each future feature must have a separate patch module, exact preconditions, postconditions, APK rebuild/signature checks, runtime test, and a user-device result before it is marked complete.
