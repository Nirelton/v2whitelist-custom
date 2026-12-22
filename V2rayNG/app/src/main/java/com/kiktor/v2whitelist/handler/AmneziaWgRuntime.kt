package com.kiktor.v2whitelist.handler

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.util.Log
import android.os.SystemClock
import org.amnezia.awg.GoBackend
import org.amnezia.awg.config.Config
import org.amnezia.awg.util.SharedLibraryLoader
import java.io.ByteArrayInputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.ExecutorCompletionService
import java.util.concurrent.TimeUnit

/**
 * Thin runtime adapter for the official AmneziaWG userspace engine.
 *
 * The app's existing V2RayVpnService owns the Android VPN interface. This adapter
 * attaches the AWG userspace engine to that already-established TUN descriptor,
 * avoiding a second competing Android VpnService.
 */
object AmneziaWgRuntime {
    private const val TAG = "AmneziaWgRuntime"
    private const val INTERFACE_NAME = "awg0"
    private val probeExecutor = Executors.newFixedThreadPool(4) { task ->
        Thread(task, "awg-service-probe").apply { isDaemon = true }
    }

    @Volatile
    private var activeHandle: Int = -1

    @Volatile
    private var preparedConfigRaw: String? = null

    @Volatile
    private var preparedConfig: Config? = null

    /**
     * Resolve endpoint hostnames BEFORE the Android VPN installs full-tunnel routes.
     * The official AmneziaWG GoBackend does this before Builder.establish(): the
     * userspace serializer silently omits a peer endpoint when DNS resolution fails.
     */
    @Synchronized
    fun prepareConfig(rawConfig: String): Config {
        val config = parseRawConfig(rawConfig)
        resolvePeerEndpoints(config)
        preparedConfigRaw = rawConfig
        preparedConfig = config
        return config
    }

    @Synchronized
    fun parseConfig(rawConfig: String): Config {
        if (preparedConfigRaw == rawConfig) {
            preparedConfig?.let { return it }
        }
        return parseRawConfig(rawConfig)
    }

    private fun parseRawConfig(rawConfig: String): Config {
        require(rawConfig.isNotBlank()) { "AmneziaWG configuration is empty" }
        val input = ByteArrayInputStream(rawConfig.toByteArray(Charsets.UTF_8))
        val config = Config.parse(input)
        require(config.getPeers().isNotEmpty()) { "AmneziaWG configuration has no [Peer] section" }
        require(config.getInterface().getAddresses().isNotEmpty()) { "AmneziaWG configuration has no Interface Address" }
        require(config.getPeers().any { it.getEndpoint().isPresent }) {
            "AmneziaWG configuration has no Peer Endpoint"
        }
        return config
    }

    private fun resolvePeerEndpoints(config: Config) {
        val endpoints = config.getPeers().mapNotNull { it.getEndpoint().orElse(null) }
        require(endpoints.isNotEmpty()) { "AmneziaWG configuration has no Peer Endpoint" }

        repeat(10) { attempt ->
            val unresolved = endpoints.filter { it.getResolved().orElse(null) == null }
            if (unresolved.isEmpty()) {
                Log.i(TAG, "Resolved all ${endpoints.size} AmneziaWG endpoint(s) before VPN routing")
                return
            }
            Log.w(
                TAG,
                "AmneziaWG endpoint DNS unresolved (attempt ${attempt + 1}/10): " +
                    unresolved.joinToString { it.getHost() }
            )
            if (attempt < 9) SystemClock.sleep(1_000L)
        }

        val unresolvedHosts = endpoints
            .filter { it.getResolved().orElse(null) == null }
            .joinToString { it.getHost() }
        throw IllegalStateException("Unable to resolve AmneziaWG endpoint DNS: $unresolvedHosts")
    }

    @Synchronized
    fun start(
        context: Context,
        tunFd: Int,
        config: Config,
        protectSocket: (Int) -> Boolean
    ) {
        require(tunFd >= 0) { "Invalid TUN file descriptor" }
        stop()

        SharedLibraryLoader.loadSharedLibrary(context.applicationContext, "wg-go")
        // The Go userspace serializer only emits endpoints with a resolved numeric
        // address. Refuse to start a tunnel with a silently missing endpoint.
        val goConfig = config.toAwgUserspaceString()
        val expectedEndpoints = config.getPeers().count { it.getEndpoint().isPresent }
        val serializedEndpoints = goConfig.lineSequence().count { it.startsWith("endpoint=") }
        check(expectedEndpoints > 0 && serializedEndpoints == expectedEndpoints) {
            "AmneziaWG endpoint is missing after DNS resolution; reconnect after network is available"
        }
        val handle = GoBackend.awgTurnOn(
            INTERFACE_NAME,
            tunFd,
            goConfig
        )
        check(handle >= 0) { "AmneziaWG engine failed to start (code $handle)" }

        try {
            val socketV4 = GoBackend.awgGetSocketV4(handle)
            if (socketV4 >= 0) check(protectSocket(socketV4)) { "Failed to protect AmneziaWG IPv4 socket" }

            val socketV6 = GoBackend.awgGetSocketV6(handle)
            if (socketV6 >= 0) check(protectSocket(socketV6)) { "Failed to protect AmneziaWG IPv6 socket" }

            activeHandle = handle
            Log.i(TAG, "AmneziaWG userspace engine started: ${GoBackend.awgVersion()}")
        } catch (t: Throwable) {
            GoBackend.awgTurnOff(handle)
            throw t
        }
    }

    data class ConnectivityProbeResult(
        val youtubeReachable: Boolean,
        val telegramReachable: Boolean,
        val youtubeLatencyMs: Long = -1L,
        val telegramLatencyMs: Long = -1L
    ) {
        // Both target services must work; generic Internet reachability is insufficient.
        val internetReachable: Boolean
            get() = youtubeReachable && telegramReachable
    }

    fun probeConnectivity(context: Context): ConnectivityProbeResult {
        // The VPN-owning app's ordinary sockets may bypass its own VpnService.
        // Select the actual VPN Network explicitly so these checks measure the AWG
        // tunnel rather than accidentally measuring the carrier's direct route.
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return ConnectivityProbeResult(false, false)
        var vpnNetwork: Network? = null
        val networkWaitDeadline = SystemClock.elapsedRealtime() + 3_000L
        while (vpnNetwork == null && SystemClock.elapsedRealtime() < networkWaitDeadline) {
            val active = manager.activeNetwork
            vpnNetwork = (listOfNotNull(active) + manager.allNetworks.toList())
                .distinct()
                .firstOrNull { network ->
                    manager.getNetworkCapabilities(network)
                        ?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true
                }
            if (vpnNetwork == null) SystemClock.sleep(100L)
        }
        val selectedVpnNetwork = vpnNetwork ?: run {
            Log.w(TAG, "AWG probe skipped: Android did not expose the VPN network within 3 seconds")
            return ConnectivityProbeResult(false, false)
        }

        val checks = listOf(
            Callable { true to probeUrl(selectedVpnNetwork, "https://www.youtube.com/generate_204", setOf("youtube.com")) },
            Callable { false to probeUrl(selectedVpnNetwork, "https://web.telegram.org/", setOf("web.telegram.org", "telegram.org", "t.me")) },
            Callable { false to probeUrl(selectedVpnNetwork, "https://telegram.org/", setOf("telegram.org", "t.me")) },
            Callable { false to probeUrl(selectedVpnNetwork, "https://t.me/", setOf("t.me", "telegram.org")) }
        )
        val completion = ExecutorCompletionService<Pair<Boolean, Long>>(probeExecutor)
        val futures = checks.map { completion.submit(it) }
        var youtubeLatency = -1L
        var telegramLatency = -1L
        var completed = 0
        val deadline = SystemClock.elapsedRealtime() + 5_500L
        try {
            while (completed < checks.size && (youtubeLatency <= 0L || telegramLatency <= 0L)) {
                val remaining = deadline - SystemClock.elapsedRealtime()
                if (remaining <= 0L) break
                val future = completion.poll(remaining, TimeUnit.MILLISECONDS) ?: break
                completed++
                val result = runCatching { future.get() }.getOrNull() ?: continue
                if (result.first && result.second > 0L) {
                    youtubeLatency = result.second
                } else if (!result.first && result.second > 0L && telegramLatency <= 0L) {
                    telegramLatency = result.second
                }
            }
        } catch (_: InterruptedException) {
            Thread.currentThread().interrupt()
        } finally {
            futures.forEach { if (!it.isDone) it.cancel(true) }
        }
        return ConnectivityProbeResult(
            youtubeReachable = youtubeLatency >= 0L,
            telegramReachable = telegramLatency >= 0L,
            youtubeLatencyMs = youtubeLatency,
            telegramLatencyMs = telegramLatency
        )
    }

    private fun probeUrl(network: Network, address: String, allowedHosts: Set<String>): Long {
        val connection = runCatching {
            network.openConnection(URL(address)) as HttpURLConnection
        }.getOrNull() ?: return -1L
        val startedAt = SystemClock.elapsedRealtime()
        return try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 4_500
            connection.readTimeout = 4_500
            connection.instanceFollowRedirects = true
            connection.useCaches = false
            connection.setRequestProperty("User-Agent", "V2Whitelist/AmneziaWG-HealthCheck")
            val responseCode = connection.responseCode
            val finalHost = connection.url.host.lowercase()
            val hostAllowed = allowedHosts.any { host ->
                finalHost == host || finalHost.endsWith(".$host")
            }
            if (hostAllowed && responseCode in 200..399) {
                (SystemClock.elapsedRealtime() - startedAt).coerceAtLeast(1L)
            } else {
                -1L
            }
        } catch (_: Exception) {
            -1L
        } finally {
            connection.disconnect()
        }
    }

    @Synchronized
    fun stop() {
        val handle = activeHandle
        if (handle >= 0) {
            activeHandle = -1
            runCatching { GoBackend.awgTurnOff(handle) }
                .onFailure { Log.e(TAG, "Failed to stop AmneziaWG engine", it) }
        }
    }

    data class TrafficStats(val rxBytes: Long, val txBytes: Long)

    /** Reads native WireGuard counters without depending on the Xray core. */
    fun trafficStats(): TrafficStats {
        val handle = activeHandle
        if (handle < 0) return TrafficStats(0L, 0L)
        val config = GoBackend.awgGetConfig(handle) ?: return TrafficStats(0L, 0L)
        var rx = 0L
        var tx = 0L
        for (line in config.lineSequence()) {
            when {
                line.startsWith("rx_bytes=") -> rx += line.substringAfter('=').toLongOrNull() ?: 0L
                line.startsWith("tx_bytes=") -> tx += line.substringAfter('=').toLongOrNull() ?: 0L
            }
        }
        return TrafficStats(rx, tx)
    }

    fun isRunning(): Boolean = activeHandle >= 0

    fun lastHandshakeSeconds(): Long {
        val handle = activeHandle
        if (handle < 0) return -3L
        val config = GoBackend.awgGetConfig(handle) ?: return -2L
        return config.lineSequence()
            .firstOrNull { it.startsWith("last_handshake_time_sec=") }
            ?.substringAfter('=')
            ?.toLongOrNull()
            ?: 0L
    }
}
