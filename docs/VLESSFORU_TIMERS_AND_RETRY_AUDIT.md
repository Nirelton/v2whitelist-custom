# VlessForU 2.1.1 — retry and timer audit

APK: official release `v2.1.1.apk`  
Package: `com.vlessforu.vpn.debug`  
SHA-256: `9df55d5cffb640c78e2d80e2d13c302426daa0593df4cf08b330bf3e97174f7d`  
Analysis: JADX + Apktool output from GitHub Actions artifact `vlessforu-2.1.1-analysis`.

## 1. Exact source of “Нет связи. Повтор через N с...”

Resource string:
- `apktool/res/values/strings.xml`, key `status_no_connection_retry`: `Нет связи. Повтор через %1$d с...`
- Also localized in `values-ru/strings.xml`.

Runtime logic:
- `jadx/sources/com/vlessforu/vpn/service/VlessForUVpnService.java` declares `public static final long[] FAILOVER_BACKOFF_MS = {0, 5000, 15000, 30000, 60000};`.
- `jadx/sources/com/vlessforu/vpn/net/NetworkProbe$observe$2.java` reads `failoverStep`, clamps it to the last array index, takes the delay, then increments `failoverStep`.
- For a positive delay, it updates the VPN notification with `status_no_connection_retry`, sets `retryPending=true`, publishes `_retryAtMs = currentTimeMillis + delay`, optionally holds a wake lock, schedules an Android alarm (depending on WakeLevel), and waits with a coroutine delay.
- After the delay, if Doze has cut the app's network, it changes the notification to `status_waiting_doze` and leaves retry pending until the device wakes. Otherwise it clears retry pending and launches another connect/failover attempt.

**Actual retry sequence:** first pass is immediate (`0`), then **5 s → 15 s → 30 s → 60 s**. The array is capped at its last element, so subsequent waits remain 60 seconds until the retry sequence is reset. A reset of `failoverStep` to zero is visible in `VlessForUVpnService.connect$default` on the fresh-connect path (`if (!z2)`); `onConnected` clears `_retryAtMs`, but does not itself visibly reset `failoverStep` in the decompiled code.

This is the exact timer the user described. It is not a user-facing preference in the stock app: it is a hard-coded constant array in the VPN service.

## 2. Other retry / recovery / network timers found

| Behaviour | Value | Source / meaning |
|---|---:|---|
| VPN failover retry backoff | 0 / 5 / 15 / 30 / 60 s, then capped at 60 s | `VlessForUVpnService.FAILOVER_BACKOFF_MS`; exact notification described above |
| WakeLevel `ECONOMY` | no periodic wake alarm (`0 ms`) | `WakeLevel.checkIntervalMs`; economy mode avoids scheduled wake-ups |
| WakeLevel `BALANCED` | 15 min | `WakeLevel("balanced", 900000L, false, false)` |
| WakeLevel `ALWAYS_CONNECTED` | 5 min | `WakeLevel("connected", 300000L, true, false)`; this is the default |
| WakeLevel `NO_SLEEP` | no periodic alarm (`0 ms`) | `WakeLevel("no_sleep", 0L, true, true)`; keeps device awake instead |
| Wi-Fi / cellular whitelist confirmation | 5 s between samples; up to 3 observations | `NetworkProbe.java`; waits 5 seconds and rechecks physical network before confirming a whitelist classification |
| Traffic statistics polling | 1 s with screen on; 5 s with screen off | `VlessForUVpnService$startStats$1.java` |
| Periodic subscription refresh | 45 min interval; 15–45 min flex window | `VlessForUApp.java`; WorkManager periodic worker requires `NetworkType.CONNECTED` |
| WorkManager retry backoff for subscription refresh | starts at 60 s, clamped to 10 s–5 h | `VlessForUApp.java`; `BackoffPolicy.EXPONENTIAL` |
| Server-test batch pacing | 100 ms | `ServerTester$urlTestMany$3.java`; short internal pacing, not a reconnect timer |
| VPN teardown watchdog | 10 s | `VlessForUVpnService.java`; logs if previous connection is still stopping |
| Wi-Fi auto-resume watcher | 3 s | `VlessForUVpnService.java`; delayed recheck after Wi-Fi state event |
| TUN lock acquisition polling | 50 ms | `VlessForUVpnService.java`; internal mutex polling, not a network retry |
| Subscription refresh UI completion wait | engine duration + 300 ms | `MainViewModel$refreshSubscription$1.java`; UI state only |

## 3. User-facing setting that affects reconnect behaviour

`com.vlessforu.vpn.core.WakeLevel` contains four modes:
- `ECONOMY`: `checkIntervalMs=0`, does not keep awake while reconnecting.
- `BALANCED`: `900000 ms` (15 min), does not keep awake while reconnecting.
- `ALWAYS_CONNECTED`: `300000 ms` (5 min), keeps awake while reconnecting; this is `WakeLevel.DEFAULT`.
- `NO_SLEEP`: `0 ms` periodic alarm, keeps awake and never sleeps.

These modes control scheduled wake-ups / power management, **not** the hard-coded 0/5/15/30/60-second failover backoff itself.

## 4. Recommended modification point

For making the reconnect delay configurable, the clean first target is to replace `FAILOVER_BACKOFF_MS` with a persisted preference (or a small typed reconnect policy) and expose the desired policy in app settings. Keep the existing progressive backoff as the default to avoid retry storms. A simpler single interval setting could be added, but should preserve:
- immediate first retry or an explicitly selected initial delay;
- capped backoff to avoid hammering the network;
- cancellation when the user disconnects or starts a fresh connection;
- Doze-aware wake-up behaviour;
- `_retryAtMs` / notification countdown consistency.

Changing only the string resource changes wording, not the actual delay. Changing only the array changes the runtime schedule but does not make it configurable in the UI.

## 5. Analysis caveats / next pass

- JADX output is decompiled Java from DEX, not the original Kotlin/Gradle source. Coroutine state machines and some generated names are reconstructed; verify critical edits against smali/bytecode and runtime behaviour.
- `libgojni.so` is a large native Go library. The reconnect countdown and notification path above are in the Java/Kotlin layer; the native core may have separate internal timeouts that require a distinct string/constant scan.
- This is a focused audit of retry, wake, monitoring, subscription scheduling, and network-confirmation timers, not a claim that every numeric timeout in every bundled third-party library has been catalogued.
