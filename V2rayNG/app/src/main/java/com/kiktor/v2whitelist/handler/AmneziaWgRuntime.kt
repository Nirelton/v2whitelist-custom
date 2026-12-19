package com.kiktor.v2whitelist.handler

import android.content.Context
import android.util.Log
import org.amnezia.awg.GoBackend
import org.amnezia.awg.config.Config
import org.amnezia.awg.util.SharedLibraryLoader
import java.io.ByteArrayInputStream
import java.net.HttpURLConnection
import java.net.URL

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
        val internetReachable: Boolean
    )

    fun probeConnectivity(): ConnectivityProbeResult {
        val youtube = probeUrl("https://www.youtube.com/generate_204")
        val telegram = probeUrl("https://telegram.org/")
        val genericInternet = if (!youtube && !telegram) {
            probeUrl("https://www.google.com/generate_204")
        } else {
            false
        }
        return ConnectivityProbeResult(
            youtubeReachable = youtube,
            telegramReachable = telegram,
            internetReachable = youtube || telegram || genericInternet
        )
    }

    private fun probeUrl(address: String): Boolean {
        val connection = runCatching { URL(address).openConnection() as HttpURLConnection }.getOrNull()
            ?: return false
        return try {
            connection.requestMethod = "GET"
            connection.connectTimeout = 4_500
            connection.readTimeout = 4_500
            connection.instanceFollowRedirects = true
            connection.useCaches = false
            connection.setRequestProperty("User-Agent", "V2Whitelist/AmneziaWG-HealthCheck")
            connection.responseCode in 200..399
        } catch (_: Exception) {
            false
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
