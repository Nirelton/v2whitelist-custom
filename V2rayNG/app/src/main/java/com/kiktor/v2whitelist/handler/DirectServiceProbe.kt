package com.kiktor.v2whitelist.handler

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.util.Log
import com.kiktor.v2whitelist.AppConfig
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.ExecutorCompletionService
import java.util.concurrent.TimeUnit

/**
 * Checks the two target services over the physical network, explicitly bypassing
 * the app's VPN network. This is an availability test, not an attempt to infer
 * whether an operator whitelist is enabled.
 */
object DirectServiceProbe {
    private const val TAG = "DirectServiceProbe"
    private const val TIMEOUT_MS = 3_500
    private val probeExecutor = Executors.newFixedThreadPool(4) { task ->
        Thread(task, "v2w-direct-probe").apply { isDaemon = true }
    }

    fun areYoutubeAndTelegramReachable(context: Context): Boolean {
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return false
        // When our VPN is active, test only its recorded physical underlay.
        // Probing every non-VPN network can incorrectly disconnect the tunnel
        // because an idle Wi-Fi/cellular network happens to reach the services.
        val networks = if (SettingsManager.isVpnMode() && V2RayServiceManager.isRunning()) {
            listOfNotNull(V2RayServiceManager.getUnderlyingNetworkForDirectProbe())
        } else {
            listOfNotNull(manager.activeNetwork).filter { network ->
                manager.getNetworkCapabilities(network)
                    ?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) != true
            }
        }

        for (network in networks) {
            // Probe YouTube and Telegram mirrors in parallel: a blocked Telegram
            // hostname must not serialize three full connection timeouts.
            val checks = listOf(
                Callable { true to probe(network, "https://www.youtube.com/generate_204", setOf("youtube.com")) },
                Callable { false to probe(network, "https://web.telegram.org/", setOf("web.telegram.org", "telegram.org", "t.me")) },
                Callable { false to probe(network, "https://telegram.org/", setOf("telegram.org", "t.me")) },
                Callable { false to probe(network, "https://t.me/", setOf("t.me", "telegram.org")) }
            )
            val completion = ExecutorCompletionService<Pair<Boolean, Boolean>>(probeExecutor)
            val futures = checks.map { completion.submit(it) }
            var youtube = false
            var telegram = false
            var completed = 0
            val deadline = android.os.SystemClock.elapsedRealtime() + TIMEOUT_MS + 1_000L
            try {
                while (completed < checks.size && !(youtube && telegram)) {
                    val remaining = deadline - android.os.SystemClock.elapsedRealtime()
                    if (remaining <= 0L) break
                    val future = completion.poll(remaining, TimeUnit.MILLISECONDS) ?: break
                    completed++
                    val result = runCatching { future.get() }.getOrDefault(false to false)
                    if (result.first) youtube = youtube || result.second
                    else telegram = telegram || result.second
                }
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
            } finally {
                futures.forEach { if (!it.isDone) it.cancel(true) }
            }
            Log.d(TAG, "Direct probe on $network: YouTube=$youtube Telegram=$telegram")
            if (youtube && telegram) return true
        }
        return false
    }

    private fun probe(network: Network, address: String, allowedHosts: Set<String>): Boolean {
        val connection = runCatching {
            network.openConnection(URL(address)) as HttpURLConnection
        }.getOrNull() ?: return false
        return try {
            connection.requestMethod = "GET"
            connection.connectTimeout = TIMEOUT_MS
            connection.readTimeout = TIMEOUT_MS
            connection.instanceFollowRedirects = true
            connection.useCaches = false
            connection.setRequestProperty("User-Agent", "V2Whitelist/DirectServiceProbe")
            val responseCode = connection.responseCode
            val finalHost = connection.url.host.lowercase()
            val hostAllowed = allowedHosts.any { host ->
                finalHost == host || finalHost.endsWith(".$host")
            }
            hostAllowed && responseCode in 200..399
        } catch (_: Exception) {
            false
        } finally {
            connection.disconnect()
        }
    }
}
