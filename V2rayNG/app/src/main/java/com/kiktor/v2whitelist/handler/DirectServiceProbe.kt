package com.kiktor.v2whitelist.handler

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.util.Log
import com.kiktor.v2whitelist.AppConfig
import java.net.HttpURLConnection
import java.net.URL

/**
 * Checks the two target services over the physical network, explicitly bypassing
 * the app's VPN network. This is an availability test, not an attempt to infer
 * whether an operator whitelist is enabled.
 */
object DirectServiceProbe {
    private const val TAG = "DirectServiceProbe"
    private const val TIMEOUT_MS = 3_500

    fun areYoutubeAndTelegramReachable(context: Context): Boolean {
        val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return false
        val networks = manager.allNetworks.mapNotNull { network ->
            val capabilities = manager.getNetworkCapabilities(network) ?: return@mapNotNull null
            if (!capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) ||
                capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
            ) {
                return@mapNotNull null
            }
            network
        }.sortedBy { network ->
            val capabilities = manager.getNetworkCapabilities(network)
            when {
                capabilities?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true -> 0
                capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true -> 1
                capabilities?.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) == true -> 2
                else -> 3
            }
        }

        for (network in networks) {
            val youtube = probe(
                network,
                "https://www.youtube.com/generate_204",
                setOf("youtube.com")
            )
            val telegram = probe(
                network,
                "https://web.telegram.org/",
                setOf("web.telegram.org", "telegram.org", "t.me")
            ) || probe(
                network,
                "https://telegram.org/",
                setOf("telegram.org", "t.me")
            ) || probe(network, "https://t.me/", setOf("t.me", "telegram.org"))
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
