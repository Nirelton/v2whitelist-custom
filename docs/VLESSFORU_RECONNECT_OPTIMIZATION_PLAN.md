# VlessForU 2.1.1 — reconnect optimisation investigation

## Confirmed behaviour

The service's failover coroutine is `NetworkProbe$observe$2`. It:
1. Calls `holdAwake()`.
2. Waits according to `VlessForUVpnService.FAILOVER_BACKOFF_MS = {0, 5000, 15000, 30000, 60000}` unless this is an immediate failover.
3. Checks `getNetworkCutByDoze()`.
4. If Doze did not cut the app's network, clears `retryPending`, updates the notification to reconnecting, and calls `connect$default(...)` for a full failover.

The important gap: this failover coroutine does not visibly consult `NetworkProbe.condition` / `NetworkCondition.OFFLINE` before starting the next full connection attempt. The app has a separate `NetworkProbe.refresh()` implementation that classifies `OFFLINE`, `LIMITED`, `NORMAL`, and `RESTRICTED_LTE`, but that classification is not used as a gate at the final failover decision shown above.

The service already has a retry-pending mechanism:
- `retryPending` and `_retryAtMs` are used for notification/UI state.
- `scheduleWake(ms)` schedules an AlarmManager wake-up with action `com.vlessforu.vpn.WAKE`.
- `wakeUp(reason)` retries by calling `connect$default` when `retryPending` is true.
- `watchWifi()` registers a Wi-Fi-specific callback for the app's Wi-Fi routing/auto-resume logic; it is not a general validated-internet callback.

## Proposed behaviour change

Do not conflate an unreachable server with no usable internet:

1. **Global offline / unvalidated network:** do not run full server selection and connection attempts. Keep the VPN service and kill-switch state intact, publish a quiet waiting status, and use a low-cost recovery watcher.
2. **Internet is back:** resume one failover attempt promptly; do not wait for a long capped retry interval.
3. **Internet exists but current VPN server is dead:** retain fast failover to another server, using the existing retry/backoff path.
4. **Internet is limited/intermittent:** use a short confirmation window with hysteresis (e.g. require a validated result to remain stable across two checks) to avoid flapping between offline and reconnecting.
5. **No retry storm:** one in-flight reconnect only; cancel pending callbacks/alarms on manual disconnect or fresh user connect.
6. **Power:** do not hold a long wake lock or wake the device every few seconds while the network is unavailable.

## Important implementation detail

A naive check of `NetworkCondition.OFFLINE` and then simply returning from the failover coroutine would strand the VPN in a pending state: the service's current Wi-Fi watcher is not a general mobile-network recovery trigger. The patch must pair the offline gate with a real resume path (preferably `ConnectivityManager.registerDefaultNetworkCallback` and `NET_CAPABILITY_VALIDATED`, with a conservative periodic fallback for Doze/OEM behaviour), or otherwise it must explicitly reschedule `wakeUp` and recheck without launching a full connection.

The current implementation's `wakeUp()` retries unconditionally when `retryPending` is true, so that path also needs the same network gate; otherwise it bypasses the new protection.

## APK rebuild / installation constraints

The available artefact is a JADX + Apktool decompilation, not the original Gradle/Kotlin project. A practical first modified build can be produced by patching smali/resources in the Apktool tree, rebuilding with Apktool, zipaligning, and signing with a new test key.

Because the original signing private key is not available, a modified APK signed by our key cannot be installed as an in-place update over the official app. The safest test delivery is a side-by-side package ID (for example `com.vlessforu.vpn.debug.mod`) and a distinct app label. The official app remains installed and untouched. If the user instead wants to replace the official installation, Android will require uninstalling the original first, which risks losing app-local data.

## Validation checklist before delivery

- Apktool rebuild succeeds.
- APK passes zipalign and apksigner verification.
- Manifest package/authorities and launcher/service entries are internally consistent.
- App installs alongside official VlessForU.
- App starts, imports config/subscription, connects, manually disconnects.
- Simulated/real loss of internet does not trigger repeated full server scans or long wake locks.
- Restoring internet resumes one connection attempt quickly.
- Manual connect/disconnect and kill-switch behaviour remain correct.
- Regression checks for restricted LTE / whitelist classification and Wi-Fi auto-resume.

## Status — integrated build 2026-12-23

- The failover backoff is patched to `[0, 5, 15, 30]` seconds; the 60-second step is removed.
- `wakeUp()` now checks `NetworkProbe.condition` and does not cancel the pending failover job or launch an immediate connection while the state is explicitly `OFFLINE`.
- `LIMITED` and `RESTRICTED_LTE` are not blocked. The existing failover job remains responsible for its scheduled retry, so this patch does not strand the service by returning from the failover coroutine.
- No signal-strength threshold, scanner timing, ping cutoff, or VPN/TUN lifecycle logic was changed.
- CI build `51215928482` passed Apktool rebuild, zipalign, and APK signature verification.
- Runtime behaviour still requires phone testing, especially whether the existing NetworkProbe/network callbacks promptly leave `OFFLINE` after mobile data returns and whether the 30-second fallback is acceptable on the user's carrier.
