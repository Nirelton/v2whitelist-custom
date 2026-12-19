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

    @Synchronized
    fun parseConfig(rawConfig: String): Config {
        require(rawConfig.isNotBlank()) { "AmneziaWG configuration is empty" }
        val input = ByteArrayInputStream(rawConfig.toByteArray(Charsets.UTF_8))
        val config = Config.parse(input)
        require(config.getPeers().isNotEmpty()) { "AmneziaWG configuration has no [Peer] section" }
        require(config.getInterface().getAddresses().isNotEmpty()) { "AmneziaWG configuration has no Interface Address" }
        return config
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
        val handle = GoBackend.awgTurnOn(
            INTERFACE_NAME,
            tunFd,
            config.toAwgUserspaceString()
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
            Callable { probeUrl(selectedVpnNetwork, "https://www.youtube.com/generate_204", setOf("youtube.com")) },
            Callable { probeUrl(selectedVpnNetwork, "https://web.telegram.org/", setOf("web.telegram.org", "telegram.org", "t.me")) },
            Callable { probeUrl(selectedVpnNetwork, "https://telegram.org/", setOf("telegram.org", "t.me")) },
            Callable { probeUrl(selectedVpnNetwork, "https://t.me/", setOf("t.me", "telegram.org")) }
        )
        val latencies = runCatching {
            probeExecutor.invokeAll(checks, 5_500L, TimeUnit.MILLISECONDS)
                .map { future -> runCatching { future.get() }.getOrDefault(-1L) }
        }.getOrDefault(emptyList())
        val youtubeLatency = latencies.getOrNull(0) ?: -1L
        val telegramLatency = latencies.drop(1).firstOrNull { it >= 0L } ?: -1L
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
