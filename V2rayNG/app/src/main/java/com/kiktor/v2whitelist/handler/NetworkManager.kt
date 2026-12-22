package com.kiktor.v2whitelist.handler

import android.content.Context
import android.util.Log
import com.kiktor.v2whitelist.handler.GeekModeLogger
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.R
import com.kiktor.v2whitelist.util.MessageUtil
import kotlinx.coroutines.delay
import kotlinx.coroutines.async
import java.net.InetSocketAddress
import java.net.Socket

object NetworkManager {

    /**
     * Ожидает появления реального доступа в интернет с таймаутом (не более maxWaitMs).
     * Защищает кэш серверов от удаления при выключенном WiFi или отсутствии сети.
     */
    suspend fun waitForInternet(context: Context, maxWaitMs: Long = 5000L) {
        val checkEnabled = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsBool(AppConfig.PREF_NETWORK_CHECK_ENABLED, true)
        if (!checkEnabled) return

        val startTime = System.currentTimeMillis()
        var isWaiting = false
        while (System.currentTimeMillis() - startTime < maxWaitMs) {
            val hasInternet = checkInternetStatus() != 2

            if (hasInternet) {
                if (isWaiting) {
                    GeekModeLogger.log("Network", "waitForInternet: Интернет появился")
                }
                return
            }

            if (!isWaiting) {
                GeekModeLogger.log("Network", "waitForInternet: Нет прямого доступа в интернет. Ожидание сети...")
                isWaiting = true
            }
            MessageUtil.sendMsg2UI(context, AppConfig.MSG_UI_STATUS_UPDATE, context.getString(R.string.status_waiting_for_network))
            
            delay(1500)
        }
        GeekModeLogger.log("Network", "waitForInternet: таймаут ожидания сети (${maxWaitMs}ms), продолжаем работу")
    }

    /**
     * Проверяет состояние интернета.
     * @return 0 - OK (YouTube и Telegram доступны), 1 - WHITELIST_LIMITED (цели недоступны, но доступен Яндекс), 2 - NO_INTERNET
     */
    fun checkInternetStatus(): Int {
        val checkEnabled = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsBool(AppConfig.PREF_NETWORK_CHECK_ENABLED, true)
        if (!checkEnabled) {
            if (!V2RayServiceManager.isRunning()) {
                AndroidEsapManager.resolveNetworkContext(0)
            }
            return 0 // OK
        }

        var url1 = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsString(AppConfig.PREF_NETWORK_CHECK_URL_1, "google.com") ?: "google.com"
        var url2 = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsString(AppConfig.PREF_NETWORK_CHECK_URL_2, "ya.ru") ?: "ya.ru"
        if (url1.isBlank()) url1 = "google.com"
        if (url2.isBlank()) url2 = "ya.ru"

        val tcpStatus = kotlinx.coroutines.runBlocking {
            com.kiktor.v2whitelist.core.domain.network.NetworkStatusChecker.checkTcpInternetStatus(url1, url2, 800L)
        }

        // A generic foreign host (for example google.com) is not a reliable
        // whitelist detector: it can remain reachable while YouTube and Telegram are
        // blocked. Classify the network against the two services the Smart Connect
        // path is actually required to restore, with Yandex as the domestic control.
        // TCP's generic Google/Yandex pair is only a fast gate, not the final
        // whitelist verdict. In particular, Google may be blocked while YouTube and
        // Telegram are reachable; do not force that network into whitelist mode before
        // checking the actual target services.
        val status = if (tcpStatus != 2) {
            val foreignUrl = if (url1.startsWith("http://", true) || url1.startsWith("https://", true)) url1 else "https://$url1"
            val domesticUrl = if (url2.startsWith("http://", true) || url2.startsWith("https://", true)) url2 else "https://$url2"
            val (configuredForeignOk, youtubeOk, telegramWebOk, telegramShortOk, domesticHttpOk) =
                kotlinx.coroutines.runBlocking {
                    kotlinx.coroutines.coroutineScope {
                        val configuredForeign = async(kotlinx.coroutines.Dispatchers.IO) {
                            checkHttpAccess(foreignUrl, 1400)
                        }
                        val youtube = async(kotlinx.coroutines.Dispatchers.IO) {
                            checkHttpAccess("https://www.youtube.com/generate_204", 1800)
                        }
                        val telegramWeb = async(kotlinx.coroutines.Dispatchers.IO) {
                            checkHttpAccess("https://web.telegram.org/", 1800)
                        }
                        val telegramShort = async(kotlinx.coroutines.Dispatchers.IO) {
                            checkHttpAccess("https://t.me/", 1800)
                        }
                        val domestic = async(kotlinx.coroutines.Dispatchers.IO) {
                            checkHttpAccess(domesticUrl, 1400)
                        }
                        listOf(
                            configuredForeign.await(),
                            youtube.await(),
                            telegramWeb.await(),
                            telegramShort.await(),
                            domestic.await()
                        )
                    }
                }
            val telegramOk = telegramWebOk || telegramShortOk
            val targetServicesOk = youtubeOk && telegramOk
            GeekModeLogger.log(
                "Network",
                "target classification: configuredForeign=$configuredForeignOk, YouTube=$youtubeOk, " +
                    "Telegram=$telegramOk, domestic=$domesticHttpOk"
            )
            classifyTargetServiceAccess(
                youtubeReachable = youtubeOk,
                telegramReachable = telegramOk,
                domesticReachable = domesticHttpOk
            )
        } else tcpStatus

        GeekModeLogger.log("Network", "classification: tcp=$tcpStatus, resolved=$status")
        if (status == 2) {
            // Если быстрый TCP-пинг показал NO_INTERNET из-за заблокированного DoT/DNS на белых списках,
            // запускаем резервную проверку белого списка (UDP DNS оператора + hardcoded IP Яндекса)
            val host2 = WhitelistDnsFallbackHelper.extractHost(url2)
            if (host2.equals("ya.ru", ignoreCase = true) || host2.equals("yandex.ru", ignoreCase = true)) {
                if (WhitelistDnsFallbackHelper.checkWhitelistHttpFallback(url2, 1500)) {
                    GeekModeLogger.log("Network", "checkInternetStatus: ya.ru accessible via Whitelist fallback -> STATUS_WHITELIST_ONLY")
                    if (!V2RayServiceManager.isRunning()) {
                        AndroidEsapManager.resolveNetworkContext(1)
                    }
                    return 1 // JAMMED (STATUS_WHITELIST_ONLY)
                }
            }
        }
        if (status != 2 && !V2RayServiceManager.isRunning()) {
            AndroidEsapManager.resolveNetworkContext(status)
        }
        return status
    }

    /**
     * Target-first network classification. Generic Google reachability is deliberately
     * excluded: the app's required services define full access, Yandex is the whitelist
     * control, and everything else is treated as no usable route.
     */
    internal fun classifyTargetServiceAccess(
        youtubeReachable: Boolean,
        telegramReachable: Boolean,
        domesticReachable: Boolean
    ): Int = when {
        youtubeReachable && telegramReachable -> 0
        domesticReachable -> 1
        else -> 2
    }

    /**
     * Проверяет доступность заданного HTTP/HTTPS URL (возвращает true, если код 200..399).
     */
    fun checkHttpAccess(urlString: String, timeoutMs: Int = 3500): Boolean {
        var conn: java.net.HttpURLConnection? = null
        return try {
            val url = java.net.URL(urlString)
            conn = (url.openConnection() as java.net.HttpURLConnection).apply {
                connectTimeout = timeoutMs
                readTimeout = timeoutMs
                instanceFollowRedirects = true
                requestMethod = "GET"
                setRequestProperty("User-Agent", "v2whitelist/${com.kiktor.v2whitelist.BuildConfig.VERSION_NAME}")
            }
            val responseCode = conn.responseCode
            responseCode in 200..399
        } catch (_: Exception) {
            val host = WhitelistDnsFallbackHelper.extractHost(urlString)
            if (host.equals("ya.ru", ignoreCase = true) || host.equals("yandex.ru", ignoreCase = true)) {
                WhitelistDnsFallbackHelper.checkWhitelistHttpFallback(urlString, timeoutMs)
            } else {
                false
            }
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }

    @Volatile
    private var lastFailureReportCheckTime = 0L
    @Volatile
    private var lastFailureReportCheckResult = false

    /**
     * Проверяет, следует ли фиксировать и отображать ошибку обновления подписки.
     * 
     * Логика:
     * - Проверяем доступность ya.ru и google.com.
     * - Если ОБА доступны (ya.ru && google.com) -> интернет полноценный, ошибка в самой подписке -> true (выводим ошибку).
     * - Если доступен только ya.ru (а google.com нет) -> белые списки / глушат зарубежный трафик -> false (игнорируем).
     * - Если оба не прошли -> интернета нет -> false (игнорируем).
     */
    fun shouldReportSubscriptionFailure(forceRefresh: Boolean = false): Boolean {
        val checkEnabled = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsBool(AppConfig.PREF_NETWORK_CHECK_ENABLED, true)
        if (!checkEnabled) return true // Assume failure is real if check is disabled

        val now = System.currentTimeMillis()
        if (!forceRefresh && (now - lastFailureReportCheckTime < 10_000L)) {
            return lastFailureReportCheckResult
        }

        var url1 = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsString(AppConfig.PREF_NETWORK_CHECK_URL_1, "google.com") ?: "google.com"
        var url2 = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsString(AppConfig.PREF_NETWORK_CHECK_URL_2, "ya.ru") ?: "ya.ru"
        if (url1.isBlank()) url1 = "google.com"
        if (url2.isBlank()) url2 = "ya.ru"

        val domesticUrl = if (url2.startsWith("http://", true) || url2.startsWith("https://", true)) url2 else "https://$url2"
        val foreignUrl = if (url1.startsWith("http://", true) || url1.startsWith("https://", true)) url1 else "https://$url1"
        val (yaOk, configuredForeignOk, youtubeOk, telegramWebOk, telegramShortOk) =
            kotlinx.coroutines.runBlocking {
                kotlinx.coroutines.coroutineScope {
                    val domestic = async(kotlinx.coroutines.Dispatchers.IO) {
                        checkHttpAccess(domesticUrl, 1400)
                    }
                    val configuredForeign = async(kotlinx.coroutines.Dispatchers.IO) {
                        checkHttpAccess(foreignUrl, 1400)
                    }
                    val youtube = async(kotlinx.coroutines.Dispatchers.IO) {
                        checkHttpAccess("https://www.youtube.com/generate_204", 1800)
                    }
                    val telegramWeb = async(kotlinx.coroutines.Dispatchers.IO) {
                        checkHttpAccess("https://web.telegram.org/", 1800)
                    }
                    val telegramShort = async(kotlinx.coroutines.Dispatchers.IO) {
                        checkHttpAccess("https://t.me/", 1800)
                    }
                    listOf(
                        domestic.await(),
                        configuredForeign.await(),
                        youtube.await(),
                        telegramWeb.await(),
                        telegramShort.await()
                    )
                }
            }
        val telegramOk = telegramWebOk || telegramShortOk
        // Subscription errors are meaningful when the two target services are reachable.
        // Requiring Google/Yandex as well would hide genuine provider failures on networks
        // where those generic endpoints are filtered independently.
        val result = youtubeOk && telegramOk

        lastFailureReportCheckTime = now
        lastFailureReportCheckResult = result
        GeekModeLogger.log(
            "Network",
            "shouldReportSubscriptionFailure: domestic=$yaOk, configuredForeign=$configuredForeignOk, " +
                "YouTube=$youtubeOk, Telegram=$telegramOk, fullAccess=$result"
        )
        return result
    }

    /**
     * Проверяет наличие активного сетевого интерфейса TUN (VPN интерфейса).
     */
    fun hasTunInterface(): Boolean {
        return try {
            val interfaces = java.net.NetworkInterface.getNetworkInterfaces() ?: return false
            interfaces.asSequence().any { it.isUp && it.name.startsWith("tun") }
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Проверяет, активен ли системный транспорт TRANSPORT_VPN (через ConnectivityManager).
     */
    fun isSystemVpnTransport(context: Context): Boolean {
        return try {
            val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? android.net.ConnectivityManager ?: return false
            val activeCaps = cm.getNetworkCapabilities(cm.activeNetwork)
            if (activeCaps?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN) == true) {
                return true
            }
            cm.allNetworks.any { net ->
                cm.getNetworkCapabilities(net)?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN) == true
            }
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Проверяет, активно ли Wi-Fi подключение.
     */
    fun isWifiActive(context: Context): Boolean {
        return try {
            val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? android.net.ConnectivityManager ?: return false
            val activeCaps = cm.getNetworkCapabilities(cm.activeNetwork)
            activeCaps?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) == true
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Проверяет, активно ли подключение по сотовой сети (Cellular/Mobile).
     */
    fun isCellularActive(context: Context): Boolean {
        return try {
            val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? android.net.ConnectivityManager ?: return false
            val activeCaps = cm.getNetworkCapabilities(cm.activeNetwork)
            activeCaps?.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR) == true
        } catch (_: Exception) {
            false
        }
    }

    /**
     * Проверяет, активно ли любое реальное VPN-соединение:
     * 1. Внутренний сервис V2RayServiceManager (ядро живо и работает)
     * 2. Системный транспорт TRANSPORT_VPN в ConnectivityManager (активное соединение в ОС)
     * 3. Локальный SOCKS5-прокси в ядре
     *
     * Примечание: hasTunInterface() намеренно не используется здесь вслепую,
     * так как висящий в ОС tun-интерфейс без работающего сервиса/процесса
     * является "зомби" и приводит к ложным срабатываниям и утечкам IP.
     */
    fun isVpnActive(context: Context): Boolean {
        if (V2RayServiceManager.isRunning()) return true
        if (isSystemVpnTransport(context)) return true
        if (SmartConnectManager.isProxyRunning(SettingsManager.getSocksPort())) return true
        return false
    }
}
