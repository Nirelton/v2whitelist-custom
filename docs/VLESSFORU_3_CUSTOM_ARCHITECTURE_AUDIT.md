# VlessForU 3.0 Custom — architecture audit

Status: investigation in progress. No application behavior has been patched in this document's commit.

Base: official VlessForU Android APK v2.1.1, package `com.vlessforu.vpn.debug`.
Working branch: `vlessforu-mod`. ProBel branches remain separate.

## User requirements

1. Add a user-facing `Scan all subscriptions` toggle. OFF: scan only the currently selected subscription (preserve current behavior). ON: scan profiles from all enabled subscriptions through the same scan coordinator. Do not merge subscriptions in storage or erase their identity; every result must retain its source subscription so users can manage it normally. Blacklist/Whitelist remains a scan policy, not a separate scanner.
2. One refresh-all action for all configured subscriptions.
3. AmneziaWG/WARP profiles participate in the same selection pipeline, but expose a per-profile routing mode: proxy/split routing versus full-device VPN.
4. Subscription refresh fallback through a Yandex-hosted relay so restricted-network users do not need a second VPN.
5. Find and remove any effective 256-server cap without creating unbounded concurrency or memory use.
6. Robust adaptive reconnect behavior on unstable or unavailable networks.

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
- Add an explicit per-profile route mode. Proxy/split mode must route only selected traffic; full VPN mode must route the device's default traffic through the tunnel.
- Do not infer this setting from the protocol name alone. Verify Android VPN routing, DNS, IPv4/IPv6, and kill-switch interactions.
- A WARP endpoint must not be declared working merely because the interface starts; validate actual reachability of required destinations and preserve the user's distinction between AI-compatible full VPN and WARP/proxy use.

### Refresh-all and Yandex relay
- Add a refresh-all coordinator that processes every eligible remote subscription independently, reports per-subscription results, and never discards a previously saved list on a failed refresh.
- Reuse the existing direct/tunnel/temp-tunnel strategies, then add a separately configurable relay transport.
- Yandex relay must be a real HTTP(S) fetch relay that retrieves the subscription body and returns it without corrupting headers/content. A Yandex DNS resolver or Function endpoint alone is not equivalent.
- Do not hard-code credentials or user subscription URLs into public source. Relay deployment/configuration and abuse protection need a secure design before implementation.
- Respect TLS validation, response-size limits, timeouts, redirects, and provider error isolation.

### Large subscriptions
- The 4 MiB response limit is confirmed, but it does not explain a scan stopping at exactly 256 parsed servers unless the subscription response itself is truncated or the parser produces only 256 entries.
- User has observed a real scan stopping at server 256 in a subscription containing thousands. Treat this as an unresolved reproducible symptom, not as disproven by the initial source search. Trace every boundary: raw response length/decompression, parser output count, database insert/query paging, active-subscription selection, `take`/`limit`/array conversions, scan batch construction, native bridge argument serialization, progress counters, and UI result pagination.
- Add diagnostic counters at each boundary: downloaded bytes, parsed unique profiles, persisted profiles, queued profiles, tested profiles, and displayed results. The first stage whose count becomes 256 identifies the truncation point. Test with a fixture containing at least 1,000 unique profiles and assert that all are queued and processed across bounded batches.
- If no server-count limit exists, improve the scan queue to process all profiles in bounded chunks with stable progress and resumability.
- Avoid simply raising body limits without streaming/size safeguards and memory testing.

### Network resilience
- Distinguish device-wide offline/unvalidated network from a reachable internet connection with an unreachable VPN endpoint.
- Gate expensive full scans/reconnect attempts while the device is offline, but keep a callback/low-cost recovery path that resumes promptly when validated connectivity returns.
- Apply the same gate to alarm/wake retry paths.
- Use hysteresis and measured connection outcomes (TCP/TLS/protocol reachability, loss, and recent successes), not a single ICMP ping threshold.
- Keep one reconnect attempt in flight, cap concurrency, use adaptive backoff, and avoid holding long wake locks during prolonged outages.
- Preserve kill-switch semantics and avoid leaking traffic during transitions.

## Implementation order

1. Finish static trace: scan pipeline and the observed 256-server stop, subscription refresh UI and coroutine call paths, routing and AmneziaWG engine integration. Add boundary counters before changing limits.
2. Create reproducible APK round-trip build and verify signature/installability before changing behavior.
3. Implement and test aggregate pool + refresh-all, preserving subscription identity.
4. Implement bounded full-list scanning and remove any confirmed truncation/size bottleneck safely.
5. Implement relay interface and Yandex transport only after relay contract and endpoint security are established.
6. Implement network recovery gate shared by failover and wake-up paths.
7. Add per-profile WARP route mode and verify full VPN vs proxy semantics.
8. Build side-by-side APK under a distinct package ID, sign consistently, verify with apksigner, and publish test artifact.

## Safety and release constraints

- Original APK signature key is unavailable. Modified builds cannot update the official installation in place.
- Use a distinct package ID and app label for side-by-side testing; do not overwrite the official app.
- A persistent signing key is required for subsequent in-place updates of the custom build. Do not commit a private keystore to the repository.
- No feature is complete until it is implemented, APK rebuilt, signature verified, and runtime behavior tested on Android.
