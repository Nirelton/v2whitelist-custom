# VlessForU 3.0 Custom — architecture audit

Status: investigation in progress. No application behavior has been patched in this document's commit.

Base: official VlessForU Android APK v2.1.1, package `com.vlessforu.vpn.debug`.
Working branch: `vlessforu-mod`. ProBel branches remain separate.

## User requirements

1. Add a user-facing `Scan all subscriptions` toggle. OFF: scan only the currently selected subscription (preserve current behavior). ON: scan profiles from all enabled subscriptions through the same scan coordinator. Do not merge subscriptions in storage or erase their identity; every result must retain its source subscription so users can manage it normally. Blacklist/Whitelist remains a scan policy, not a separate scanner.
2. One refresh-all action for all configured subscriptions.
3. Subscription refresh fallback through Yandex Translate when the normal direct/current-tunnel/temp-tunnel routes fail, with strict validation and no destructive empty updates.
4. Robust automatic reconnect on unstable or unavailable networks, with a maximum retry delay of 30 seconds.
5. Optimize connection recovery without changing the existing scanner algorithm, thresholds, batching, timing, concurrency, or selection logic.

## Confirmed existing foundations

- `NetworkProbe` already contains whitelist-mode detection, a manual override, and a transport override.
- `ServerSelector.eligible(..., whitelist, ...)` already accepts the whitelist boolean and ranks servers using recent success/failure history, liveness, and ping data.
- `ShareLinks` and `XrayJsonSubscription` already recognize AmneziaWG/WireGuard protocols; AmneziaWG configs are parsed into `ServerProfile` records.
- `SubscriptionStore` centrally stores built-in, custom, and local subscriptions.
- `ServerRepository.fetchAndStore(...)` parses subscriptions, persists server lists per subscription, and records the server count.
- Refresh currently tries an existing tunnel/direct transport sequence and can create a temporary tunnel in certain recovery cases. It does not show a Yandex relay transport.
- The visible refresh action calls `MainViewModel.refreshSubscription`, which passes only `SubscriptionStore.getActive()`. Thus the current UI action is active-subscription refresh, not a confirmed refresh-all operation.
- Response body has a hard upper bound of 4 MiB in `ServerRepository.fetchAndStore`. This is a byte-size cap, not a 256-server cap.
- Searches for literal 256 in parser/config code found port-range validation (valid port values below 256 are rejected), not an established server-count limit. No `take(256)` or equivalent server-list truncation was confirmed in parser, repository, or scanner source. `VlessParser.parseSubscription` accumulates profiles in a LinkedHashMap and returns all unique IDs. `ServerTester.urlTestMany` deduplicates by ID but has no visible 256-item truncation. Continue checking UI and service-level selection/pagination before concluding there is no effective cap.
- `ServerTester.nativePermits` limits native test operations to 6 concurrent permits. This is a concurrency limit, not a count limit; it should remain bounded and be tuned adaptively rather than removed.
- `ServerRepository.fetchAndStore` calls `source.request(4194305L)` and rejects bodies larger than 4,194,304 bytes. This confirmed 4 MiB response cap is a more plausible practical limit for very large subscriptions than a 256-server cap.
- `FAILOVER_BACKOFF_MS` is currently `{0, 5000, 15000, 30000, 60000}`. Prior audit identified that the normal failover coroutine and wake-up path need a shared network-availability gate and a reliable resume trigger.

## Design direction

### Unified pool and scan
- Preserve subscription identity and source metadata on every profile; do not flatten away ownership.
- Add an explicit `Scan all subscriptions` setting/toggle. OFF selects only the active subscription; ON builds a temporary aggregate work queue from all enabled subscriptions. The aggregate exists only for that scan and must not replace or merge persisted subscriptions.
- Preserve source subscription ID/name on each queued profile and result. Deduplicate only where safe; if the same profile appears in multiple subscriptions, retain all source memberships.
- Apply current network mode as a selection/probe policy, not as separate storage/scanner implementations.
- Make one scan coordinator own queueing, cancellation, progress, concurrency limits, and result publication.
- Ensure all profiles can be evaluated under the active mode, while mode-specific eligibility rules remain explicit and testable.

### AmneziaWG/WARP transport
- Keep the existing AmneziaWG parser and engine integration.
- WARP already works in the current VlessForU build according to the user's latest test. Do not modify its parser, engine, or routing in this phase.

### Refresh-all and Yandex relay
- Add a refresh-all coordinator that processes every eligible remote subscription independently, reports per-subscription results, and never discards a previously saved list on a failed refresh.
- Reuse the existing direct/tunnel/temp-tunnel strategies, then add a separately configurable relay transport.
- Yandex relay must be a real HTTP(S) fetch relay that retrieves the subscription body and returns it without corrupting headers/content. A Yandex DNS resolver or Function endpoint alone is not equivalent.
- Do not hard-code credentials or user subscription URLs into public source. Relay deployment/configuration and abuse protection need a secure design before implementation.
- Respect TLS validation, response-size limits, timeouts, redirects, and provider error isolation.

### Large subscriptions
- - Avoid simply raising body limits without streaming/size safeguards and memory testing.

### Network resilience
- Distinguish device-wide offline/unvalidated network from a reachable internet connection with an unreachable VPN endpoint.
- Gate expensive full scans/reconnect attempts while the device is offline, but keep a callback/low-cost recovery path that resumes promptly when validated connectivity returns.
- Apply the same gate to alarm/wake retry paths.
- Use hysteresis and measured connection outcomes (TCP/TLS/protocol reachability, loss, and recent successes), not a single ICMP ping threshold.
- Keep one reconnect attempt in flight, cap concurrency, use adaptive backoff, and avoid holding long wake locks during prolonged outages.
- Preserve kill-switch semantics and avoid leaking traffic during transitions.

## Implementation order

1. Complete static tracing of subscription refresh and scan-result persistence.
2. Implement the scan-all toggle at the input boundary, keeping subscription storage separate and persisting ping results back to each source subscription. Do not edit scanner internals.
3. Implement refresh-all as independent per-subscription operations with partial-failure isolation.
4. Add Yandex Translate fallback after existing transport routes, validating response content before parsing or persistence.
5. Improve reconnect gating consistently across normal failover and wake-up paths; keep 30-second maximum delay and allow limited/restricted connectivity.
6. Build side-by-side APK, run static checks, verify signature and metadata, then test on device.

## Safety and release constraints

- Original APK signature key is unavailable. Modified builds cannot update the official installation in place.
- Use a distinct package ID and app label for side-by-side testing; do not overwrite the official app.
- A persistent signing key is required for subsequent in-place updates of the custom build. Do not commit a private keystore to the repository.
- No feature is complete until it is implemented, APK rebuilt, signature verified, and runtime behavior tested on Android.

## Implementation kickoff — 2026-12-23

User confirmed the existing scanner and its internal logic must remain unchanged. The previously discussed 256-server observation is out of scope and is not to be investigated or modified.

### Clarified scan-all behavior
- Add a `Scan all subscriptions` toggle.
- OFF: current active-subscription scan path remains exactly as-is.
- ON: feed the existing scanner a temporary aggregate list from all enabled subscriptions.
- Keep persisted subscriptions separate and preserve profile-to-subscription ownership.
- Do not change ping thresholds, scan timing, scanner concurrency, batches, or selection algorithms.

### ProBel Yandex method — source located
The earlier ProBel code does not use a Yandex Cloud Function as the subscription relay. It uses Yandex Translate's public URL translation endpoint:

`https://translate.yandex.ru/translate?lang=en-ru&view=compact&url=<URL-encoded-subscription-url>`

The upstream implementation is in `YandexTranslateUpdater.kt` in `NullCoreDeveloper/v2whitelist` (commit `b095c568f53f16b7a9da395b9ca48d16c44690c8`). It:
- URL-encodes the original subscription URL and requests the Translate page over HTTPS.
- Extracts translated source text from a `<pre>` block (or falls back to plain text / stripped HTML).
- Decodes common HTML entities.
- Detects captcha and HTTP 429; observes Retry-After and enforces a shared request gap/cooldown.
- Persists Yandex cookies and has a separate SmartCaptcha solver with optional interactive flow.
- Uses mirror iteration and a retry pass for subscriptions.

ProBel's `SubscriptionHelper.kt` only triggers this path when whitelist/БС mode is detected, VPN is off, and `pref_update_via_yandex_on_bs` is enabled. Its `AngConfigManager.kt` disables Yandex fallback in sequential background updates; interactive refresh can enable it.

### Porting decision
Reuse the transport concept and robust response handling, not the entire ProBel implementation wholesale. VlessForU has a different subscription model, parser, persistence layer, and UI. The first implementation should be a bounded Yandex Translate fallback after VlessForU's existing direct/current-tunnel/temp-tunnel routes fail, then pass the extracted raw subscription text through VlessForU's existing parser and persistence path. It must reject captcha/HTML/error pages and must never overwrite a previously saved server list on an empty/invalid result. Keep normal TLS certificate validation. Add explicit logging of direct-vs-Yandex route and outcome.

The older Yandex Cloud Function experiment is not the ProBel mechanism: its endpoint returned HTTP 204 in connectivity tests and no bidirectional relay was verified. Do not reuse that unproven endpoint.

### Scope guard
- Existing scanner implementation and all scan parameters are frozen.
- 256-server cap investigation is explicitly out of scope.
- WARP already works and is out of scope; do not modify it.
- No ProBel classes are copied blindly into VlessForU.

## Stability patch — 2026-12-23

- The failover backoff is now bounded to `[0, 5000, 15000, 30000]` ms. The 60-second step was removed; repeated retries remain capped at 30 seconds.
- The patch is applied to the decoded APK by `tools/vlessforu-build/patch_stability.py`; the script validates the original array before changing it and validates the result afterwards.
- CI build `51210283393` completed successfully and produced artifact `vlessforu-custom-test-build`.
- Inspection of `ServerSelector.eligible`, `Measured.getAlive`, and `ServerStat.score` found no hard maximum-ping rejection threshold. A measured server is considered alive when latency is positive; latency then influences ordering/scoring. No arbitrary ping cutoff was changed.
- Automatic failover calls `VlessForUVpnService.connect()` from the existing service rather than explicitly calling `disconnect()` first. The core/TUN handoff still needs runtime validation; no deeper lifecycle change was made in this patch.
- The current artifact is validation-only: it retains the upstream package ID and uses an ephemeral CI signing key. Do not install it over the original app.


## Side-by-side package identity — 2026-12-23

- Custom build package ID is rewritten to `com.vlessforu.vpn.custom`; original remains `com.vlessforu.vpn.debug`.
- Package-scoped manifest permissions and AndroidX/FileProvider authorities are rewritten too, avoiding provider/permission collisions with the original installation.
- App label is `VlessForU 3.0 Custom`; version metadata is set to `3.0-custom` / versionCode `300`.
- This gives the custom APK its own Android app sandbox and allows it to be installed beside the original.
- The CI key is currently ephemeral. A future APK signed with a different key cannot update this side-by-side installation; a persistent private signing key must be arranged before distributing iterative update builds. The public repository must not contain that private key.


## User scope confirmation — 2026-12-23 (latest)

- WARP is already working in VlessForU; no WARP changes are requested.
- Implement the requested feature set as a coherent pass before asking for routine testing: scan all subscriptions, refresh all subscriptions, Yandex-based refresh fallback, connection recovery optimization, and stable automatic reconnect.
- The user explicitly rejects accumulating superficial UI/code patches. If a control is absent or a feature is wired incorrectly, refactor the underlying integration rather than adding another duplicate workaround.
- Existing scanner internals are a hard freeze. Only change the list supplied to it and the persistence/ownership plumbing around its results.
- The 60-second retry delay has already been removed; the maximum delay is 30 seconds. Do not make aggressive VPN lifecycle changes without evidence.


## Integrated VlessForU 3.0 Custom build — 2026-12-23

Build commit: `1d97c9f3cdd705a16ef3db7622987d92e194e7ba`  
CI run: `51215928482` (success)  
Artifact: `17612754418` (`vlessforu-3-custom-side-by-side`)

### Implemented

- **Scan all subscriptions**: a persisted switch is added to the subscription/settings UI. OFF scans the active subscription; ON supplies the existing scanner with a temporary aggregate of all non-local subscriptions. The underlying scanner and its timing/parallelism/selection rules are unchanged. Ping results are written back to each original subscription store by server ID; subscriptions remain separate.
- **Refresh all subscriptions**: a row is added to the subscription sheet. It walks non-local subscriptions sequentially through the existing `refreshFromNetwork` pipeline, uses its existing refresh mutex and route fallback, isolates ordinary per-subscription failures, and does not change the active subscription. The existing refresh state drives the progress indicator.
- **Yandex fallback**: when whitelist mode is active, a Yandex Translate transport is appended after the ordinary tunnel/direct routes (after their existing ordering logic). It encodes the subscription URL, extracts translated `<pre>` content, decodes HTML entities, rejects CAPTCHA/rate-limit/error/invalid responses, and returns validated text to the existing parser/persistence path. Normal TLS validation remains enabled. It is not attempted before the normal routes.
- **Reconnect recovery**: failover delay is capped at 30 seconds. A wake-up event no longer cancels the pending retry and connects immediately while NetworkProbe explicitly reports `OFFLINE`; `LIMITED` and `RESTRICTED_LTE` are deliberately allowed so strict-whitelist networks are not blocked.
- **Package identity**: `com.vlessforu.vpn.custom`, label `VlessForU 3.0 Custom`, version `3.0-custom` / code `300`. The original VlessForU package remains separate. WARP code and configuration handling were not modified.

### Verification and limitations

- CI successfully decoded, patched, rebuilt, zip-aligned, signed, and verified the APK.
- APK SHA-256: `88525e80f9e605c20d7793290dd20513af563c4f76720a28cdc4007402d366e6`.
- Signature verification: APK Signature Scheme v2 and v3 both valid.
- Package metadata was checked: package ID and version match the values above; target SDK 35.
- This is a build/structural verification, not a runtime test on the user's phone. Yandex availability/captcha behavior and the new UI actions still require device testing.
- CI currently creates an ephemeral signing key. Do not install an intermediate build if you need seamless in-place updates: a later APK signed with a different key cannot update it. A persistent private key must be arranged separately; never commit it to this public repository.


## Crash-fix build — 2026-12-23

- User reported that the previous custom APK exited immediately on launch.
- Static review found a Compose register-type error in the scan-all settings row: the composer object was being passed in a boolean argument slot, and its register was not restored before the following composable call. The toggle now moves the composer into the correct argument slot, passes the boolean in its own register, and restores the composer register afterwards.
- The refresh-all row's synthetic-lambda owner descriptor was corrected from a non-existent class name to the actual `SubscriptionsSheetKt$$ExternalSyntheticLambda0`.
- Scan-all ping persistence was corrected: per-subscription updates now write to each subscription's own store without replacing the active subscription's `_servers` StateFlow with another subscription's list.
- Reconnect backoff is now `[0, 5000, 15000]` ms. Both 30-second and 60-second retry steps are removed; the coroutine clamps its step index to the last array element.
- Existing scanner internals, WARP implementation, ping thresholds, and VPN/TUN lifecycle remain unchanged.

Build commit: `5500cb0360c17d615917b89f1bc7dfb3330548fc`  
CI run: `51255087129` (success)  
Artifact: `17630970315`  
APK SHA-256: `aec0bef802bc48d054741e846aebba92e1ad904904e8982c18cf9e06945ba1eb`

Verification: Apktool rebuild, zipalign, APK Signature Scheme v2/v3 verification, and package metadata check all passed. This remains structural/build verification only; the fixed APK has not been run on the user's device yet. The CI signing key remains ephemeral, so uninstall the previous custom build before installing this one; the original VlessForU app remains untouched.


## Shared subscription pool scan fix — 2026-12-23

- User reported that full scan did not work in the prior build.
- Root cause confirmed in the original scan coordinator: it accepted the supplied aggregate list, but each scanner flush called `updatePings(map, false)`, which updated only the active in-memory server list. At completion, the coroutine persisted `getCurrent()` only to the active subscription. Thus non-active subscription ping results were not retained.
- The toggle is now a live in-memory **shared subscription pool**:
  - ON: `ServerRepository._servers` is rebuilt from every non-local subscription. The server list and existing scan coordinator operate on the combined pool.
  - OFF: the repository restores the active subscription's original server list.
  - Subscription records and persisted server lists remain separate; no subscription URL or source store is merged.
  - Pool rebuilds on toggle changes, active-subscription changes, and subscription-list publication/refresh.
- Each scanner result batch is routed back through the existing ping-copy/persistence routine for every source subscription. The scanner algorithm, concurrency, batches, timing, ping thresholds, selection, and WARP code remain unchanged.
- In shared-pool mode, the scanner's original final active-only persistence is skipped so the aggregate list cannot overwrite the active subscription. Per-subscription stores are updated from each flush instead.
- The visible control is renamed to **Общий пул подписок** and explains that the displayed server pool is unified while storage remains separate.
- Yandex refresh remains deferred to the final implementation stage; no Yandex code is included in this build.

Build commit: `e6de08ec6456af0e7d4a221de2d38654b405135f`  
CI run: `51289579553` (success)  
Artifact: `17643694699`  
APK SHA-256: `b3c179ba4ead8eb10bb57e591437fdebad7c58b1ad8258227f3c277c4b84ad94`

Verification: Apktool rebuild, Android 35 AAPT2 resource linking, zipalign, APK Signature Scheme v2/v3 verification, and package metadata check passed. Runtime behavior still requires device testing.
