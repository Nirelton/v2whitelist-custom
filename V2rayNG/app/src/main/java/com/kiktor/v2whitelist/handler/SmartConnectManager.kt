package com.kiktor.v2whitelist.handler

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.net.VpnService
import android.util.Log
import androidx.core.content.ContextCompat
import com.kiktor.v2whitelist.handler.GeekModeLogger
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.dto.ProfileItem
import com.kiktor.v2whitelist.dto.SubscriptionItem
import com.kiktor.v2whitelist.dto.SubscriptionCache
import com.kiktor.v2whitelist.enums.EConfigType
import com.kiktor.v2whitelist.handler.MmkvManager
import com.kiktor.v2whitelist.handler.AngConfigManager
import com.kiktor.v2whitelist.handler.V2rayConfigManager
import com.kiktor.v2whitelist.handler.V2RayNativeManager
import com.kiktor.v2whitelist.handler.V2RayServiceManager
import com.kiktor.v2whitelist.util.MessageUtil
import com.kiktor.v2whitelist.util.Utils
import com.kiktor.v2whitelist.R
import com.kiktor.v2whitelist.core.model.NetworkBindingRule
import com.kiktor.v2whitelist.ui.LocationFilterActivity
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlinx.coroutines.GlobalScope
import kotlinx.coroutines.Job
import kotlin.random.Random
import java.util.concurrent.atomic.AtomicBoolean
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.ServerSocket
import java.net.Socket
import java.net.URL
import libv2ray.CoreCallbackHandler
import libv2ray.CoreController

class ScanningStateHolder {
    private val activeInProcess = AtomicBoolean(false)
    private val _flow = MutableStateFlow(false)
    val flow: StateFlow<Boolean> = _flow.asStateFlow()

    fun get(): Boolean {
        if (activeInProcess.get()) return true
        val isScanning = MmkvManager.decodeSettingsBool(AppConfig.PREF_IS_SCANNING, false)
        if (!isScanning) return false
        val startTime = MmkvManager.decodeSettingsLong("pref_scanning_start_time", 0L)
        if (startTime > 0 && System.currentTimeMillis() - startTime > 90_000L) {
            // Защита от зависшего лока (процесс был убит или упал во время сканирования)
            set(false)
            return false
        }
        return true
    }
    fun touch() {
        if (activeInProcess.get() || MmkvManager.decodeSettingsBool(AppConfig.PREF_IS_SCANNING, false)) {
            MmkvManager.encodeSettings("pref_scanning_start_time", System.currentTimeMillis())
        }
    }
    fun set(value: Boolean) {
        activeInProcess.set(value)
        _flow.value = value
        MmkvManager.encodeSettings(AppConfig.PREF_IS_SCANNING, value)
        if (value) {
            MmkvManager.encodeSettings("pref_scanning_start_time", System.currentTimeMillis())
        } else {
            MmkvManager.encodeSettings("pref_scanning_start_time", 0L)
        }
    }
    fun forceReset() {
        set(false)
    }
    fun compareAndSet(expect: Boolean, update: Boolean): Boolean {
        synchronized(this) {
            val current = get()
            if (current == expect) {
                set(update)
                return true
            }
            return false
        }
    }
}

object SmartConnectManager {
    private const val PREF_SERVER_SWITCH_COOLDOWN = "pref_server_switch_cooldown"

    val isScanning = ScanningStateHolder()
    private val vipFailCounters = java.util.concurrent.ConcurrentHashMap<String, Int>()

    val switchCooldown = com.kiktor.v2whitelist.core.domain.failover.ServerSwitchCooldown(
        readExternalSnapshot = {
            runCatching {
                com.kiktor.v2whitelist.core.domain.failover.ServerSwitchCooldown.decodeSnapshot(
                    MmkvManager.decodeSettingsString(PREF_SERVER_SWITCH_COOLDOWN)
                )
            }.getOrDefault(emptyMap())
        },
        writeExternalSnapshot = { snapshot ->
            runCatching {
                MmkvManager.encodeSettings(
                    PREF_SERVER_SWITCH_COOLDOWN,
                    com.kiktor.v2whitelist.core.domain.failover.ServerSwitchCooldown.encodeSnapshot(snapshot)
                )
            }
        }
    )

    suspend fun markServerFailed(guid: String) {
        if (guid.isBlank()) return
        switchCooldown.markFailure(guid)
        vipFailCounters.remove(guid)
        runCatching { MmkvManager.removeVipServer(guid) }
    }

    private fun sendStatus(context: Context, status: String) {
        isScanning.touch()
        MessageUtil.sendMsg2UI(context, AppConfig.MSG_UI_STATUS_UPDATE, status)
        // Если идёт поиск — обновляем текст уведомления (беззвучно)
        if (isScanning.get()) {
            NotificationManager.updateScanningNotification(context, status)
        }
    }


    private fun loadCustomSubs(): List<com.kiktor.v2whitelist.core.subscription.model.CustomSubData> {
        val json = MmkvManager.decodeSettingsString(AppConfig.PREF_CUSTOM_SUB_URLS)
        if (json.isNullOrEmpty()) return emptyList()
        return try {
            com.kiktor.v2whitelist.util.JsonUtil.fromJson(json, Array<com.kiktor.v2whitelist.core.subscription.model.CustomSubData>::class.java)?.toList() ?: emptyList()
        } catch (e: Exception) {
            emptyList()
        }
    }



    fun filterServerPairs(
        candidates: List<Pair<String, ProfileItem>>, 
        excludeGuid: String? = null,
        filterByScenario: Boolean = true,
        overrideInternetStatus: Int? = null
    ): List<Pair<String, ProfileItem>> {
        val disabledCustomSubIds = loadCustomSubs().filter { !it.enabled }.map { "custom_sub_${it.id}" }
        val disabledRegularSubIds = MmkvManager.decodeSubscriptions()
            .filter { !it.subscription.enabled }
            .map { it.guid }
        val disabledSubIds = (disabledCustomSubIds + disabledRegularSubIds).toSet()
        
        val filterModeStr = MmkvManager.decodeSettingsString(
            AppConfig.PREF_LOCATION_FILTER_MODE,
            AppConfig.LOCATION_FILTER_MODE_EXCLUDE
        ) ?: AppConfig.LOCATION_FILTER_MODE_EXCLUDE
        val locationMode = com.kiktor.v2whitelist.core.domain.selector.LocationFilterMode.fromString(filterModeStr)

        val filterSet = MmkvManager.decodeSettingsStringSet(AppConfig.PREF_LOCATION_FILTER_SET)
            ?: com.kiktor.v2whitelist.ui.LocationFilterActivity.getDefaultFilterSet()
            
        val groupRegexMap = com.kiktor.v2whitelist.ui.LocationFilterActivity.getGroupRegexMap()
        val filterInsecure = MmkvManager.decodeSettingsBool(AppConfig.PREF_FILTER_INSECURE_PROFILES, true)

        val scenario = SubscriptionHelper.getCurrentScenario()

        val internetStatus = overrideInternetStatus ?: NetworkManager.checkInternetStatus()
        // Imported local WireGuard/WARP profiles are an optional full-internet path,
        // not whitelist bypass candidates. Preserve the previous native-AWG exclusion
        // now that plain WARP correctly uses Xray's reserved-capable WireGuard engine.
        val networkCandidates = if (internetStatus == 1) {
            candidates.filterNot { it.second.subscriptionId.startsWith("local_awg_") }
        } else {
            candidates
        }
        val subScenariosMap = SubscriptionHelper.getSubScenariosMap()

        val config = com.kiktor.v2whitelist.core.domain.selector.SmartServerFilterConfig(
            excludeGuid = excludeGuid,
            disabledSubscriptionIds = disabledSubIds,
            filterInsecure = filterInsecure,
            locationFilterMode = locationMode,
            locationFilterSet = filterSet,
            groupRegexMap = groupRegexMap,
            appScenario = scenario,
            internetStatus = internetStatus,
            subscriptionScenariosMap = subScenariosMap,
            filterByScenario = filterByScenario
        )

        return com.kiktor.v2whitelist.core.domain.selector.SmartServerSelector.filterServerPairs(networkCandidates, config)
    }

    fun filterServers(
        allServers: List<String>,
        excludeGuid: String? = null,
        filterByScenario: Boolean = true,
        overrideInternetStatus: Int? = null
    ): List<Pair<String, ProfileItem>> {
        val candidates = allServers.mapNotNull { guid ->
            val profile = MmkvManager.decodeServerConfig(guid)
            if (profile != null && !com.kiktor.v2whitelist.core.model.PersonalServersConfig.isPersonalServer(profile.subscriptionId)) {
                guid to profile
            } else null
        }
        return filterServerPairs(candidates, excludeGuid, filterByScenario, overrideInternetStatus)
    }

    /**
     * Прямое мгновенное подключение к конкретному серверу (например, из экрана Личных серверов).
     */
    suspend fun connectDirectlyTo(context: Context, guid: String): Boolean = withContext(Dispatchers.IO) {
        val profile = MmkvManager.decodeServerConfig(guid) ?: return@withContext false
        sendStatus(context, context.getString(R.string.status_connecting_to, profile.remarks))
        connectToBest(context, Triple(guid, profile, 0L), isStartup = false)
        NotificationManager.cancelFailoverNotification()
        return@withContext true
    }

    fun cleanVipCacheForFilter() {
        val allServers = MmkvManager.decodeServerList().toSet()
        val currentVipGuids = MmkvManager.getVipCache()
        for (guid in currentVipGuids) {
            if (!allServers.contains(guid)) {
                MmkvManager.removeVipServer(guid)
                vipFailCounters.remove(guid)
            }
        }
        val currentSelected = MmkvManager.getSelectServer()
        if (currentSelected != null && currentSelected.isNotEmpty() && !allServers.contains(currentSelected)) {
            MmkvManager.setSelectServer("")
        }
    }




    private fun recordVipFailure(guid: String, remarks: String) {
        val fails = (vipFailCounters[guid] ?: 0) + 1
        vipFailCounters[guid] = fails
        if (fails >= 3) {
            GeekModeLogger.log("SmartConnect", "Top Cache: server $remarks ($guid) failed check 3 times ($fails/3), removing")
            MmkvManager.removeVipServer(guid)
            vipFailCounters.remove(guid)
        } else {
            GeekModeLogger.log("SmartConnect", "Top Cache: server $remarks ($guid) temporarily failed check ($fails/3), keeping in Top")
        }
    }

    const val SUBSCRIPTION_ID = "v2whitelist_hardcoded_sub"
    const val UPDATE_INTERVAL_MS = 60 * 60 * 1000L // 1 hour



    /**
     * Быстрый путь (Fast Path): проверяем серверы из Топ-кэша.
     */
    private suspend fun checkVipCacheAndConnect(
        context: Context,
        isStartup: Boolean = false,
        excludeGuid: String? = null,
        networkContext: com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext? = null,
        internetStatus: Int? = null,
        useSwitchCooldown: Boolean = false,
        allowCooledFallback: Boolean = true
    ): Boolean {
        val vipGuids = MmkvManager.getVipCache()
        if (vipGuids.isEmpty()) return false

        val resolvedCtx = networkContext ?: AndroidEsapManager.resolveNetworkContext(internetStatus)
        val resolvedNetStatus = internetStatus ?: if (resolvedCtx == com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext.WHITELIST) 1 else 0
        GeekModeLogger.log("SmartConnect", "Top Cache: checking ${vipGuids.size} servers (esap=$resolvedCtx)")
        
        val vipCandidates = mutableListOf<Pair<String, ProfileItem>>()
        val invalidGuids = mutableListOf<String>()
        for (guid in vipGuids) {
            val profile = MmkvManager.decodeServerConfig(guid)
            if (profile != null) {
                vipCandidates.add(Pair(guid, profile))
            } else {
                invalidGuids.add(guid)
            }
        }
        
        invalidGuids.forEach { MmkvManager.removeVipServer(it) }
        
        // Keep every protocol in the VIP candidate pool; split only at the
        // protocol-specific test boundary below.
        val rawFilteredVip = filterServerPairs(
            vipCandidates,
            excludeGuid = excludeGuid,
            overrideInternetStatus = resolvedNetStatus
        )
        val lastSuccessfulGuid = MmkvManager.getValidLastServer()
        val recentSubscriptionOrder = MmkvManager.getRecentSuccessfulSubscriptions()
            .withIndex().associate { it.value to it.index }
        val orderedVipCandidates = rawFilteredVip.sortedBy { (guid, profile) ->
            when {
                guid == lastSuccessfulGuid -> -2
                recentSubscriptionOrder.containsKey(profile.subscriptionId) ->
                    recentSubscriptionOrder[profile.subscriptionId]!! - 1
                else -> Int.MAX_VALUE
            }
        }
        val filteredVipCandidates = if (useSwitchCooldown) {
            val (freshVip, cooledVip) = switchCooldown.partitionWithFallback(
                candidates = orderedVipCandidates,
                guidSelector = { it.first },
                hardExcludeGuids = setOfNotNull(excludeGuid)
            )
            when {
                freshVip.isNotEmpty() -> freshVip
                allowCooledFallback -> cooledVip
                else -> emptyList()
            }
        } else {
            orderedVipCandidates
        }
        val (awgVipCandidates, proxyVipCandidates) = filteredVipCandidates.partition { it.second.isAmneziaWg }
        val awgFirst = shouldTryAwgBeforeProxy(filteredVipCandidates)
        if (awgFirst && awgVipCandidates.isNotEmpty() &&
            tryConnectAwgCandidates(
                context,
                awgVipCandidates,
                isStartup,
                resolvedCtx,
                comparisonCandidates = filteredVipCandidates
            )
        ) {
            GeekModeLogger.log("SmartConnect", "Top Cache: native AWG candidate passed service checks")
            return true
        }
        if (proxyVipCandidates.isEmpty()) {
            if (!awgFirst && awgVipCandidates.isNotEmpty() &&
                tryConnectAwgCandidates(
                context,
                awgVipCandidates,
                isStartup,
                resolvedCtx,
                comparisonCandidates = filteredVipCandidates
            )
            ) return true
            GeekModeLogger.log("SmartConnect", "Top Cache: no usable candidates after native AWG checks")
            return false
        }

        sendStatus(context, context.getString(R.string.status_checking_vip_servers))

        if (MmkvManager.isV2wCoreEnabled()) {
            val rejectedGuids = java.util.concurrent.ConcurrentHashMap.newKeySet<String>()
            val v2wSuccess = V2WScannerEngine.runV2WCoreScan(
                context = context,
                servers = proxyVipCandidates,
                isStartup = isStartup,
                internetStatus = resolvedNetStatus,
                sendStatus = { status -> sendStatus(context, status) },
                connectToBest = { best, startup ->
                    connectToBest(context, best, startup, isFromVipCache = true, networkContext = resolvedCtx)
                },
                showInitStatus = false,
                showNoServersStatus = false,
                cacheLeftovers = false,
                onCandidateConnected = { guid, _ -> vipFailCounters[guid] = 0 },
                onCandidateRejected = { guid, profile ->
                    if (rejectedGuids.add(guid)) {
                        recordVipFailure(guid, profile.remarks)
                    }
                }
            )
            if (v2wSuccess) {
                return true
            }
            // A v2w-core failure is an engine/scanner result, not proof that every
            // profile is dead. Do not poison the server cooldown cache here: the
            // regular Xray verifier below is the independent fallback path.
            if (!awgFirst && awgVipCandidates.isNotEmpty() &&
                tryConnectAwgCandidates(
                    context,
                    awgVipCandidates,
                    isStartup,
                    resolvedCtx,
                    comparisonCandidates = filteredVipCandidates
                )
            ) return true
            GeekModeLogger.log(
                "SmartConnect",
                "Top Cache: v2w-core found no usable candidate; falling back to regular NodeTester"
            )
            // Intentionally continue into NodeTesterManager.testServers().
        }
        
        val results = NodeTesterManager.testServers(context, proxyVipCandidates)
        val profileCheckEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)

        val validResults = results.filter { it.third < Long.MAX_VALUE }
        // A TCP-reachable server can still be useful when the generic HTTP 204
        // endpoint is filtered. Keep one bounded service-aware fallback candidate,
        // matching the normal Smart Connect chunk path instead of discarding it here.
        val serviceFallbackCandidate = results.firstOrNull { it.third == Long.MAX_VALUE }
        val verificationCandidates = validResults.take(2) + listOfNotNull(serviceFallbackCandidate)
        GeekModeLogger.log(
            "SmartConnect",
            "Top Cache verification queue: measured=${validResults.size}, " +
                "service-fallback=${if (serviceFallbackCandidate != null) 1 else 0}"
        )

        if (profileCheckEnabled) {
            val candidate = findFirstVerifiedCandidate(
                context,
                verificationCandidates,
                maxCandidates = verificationCandidates.size
            )
            if (candidate != null) {
                vipFailCounters[candidate.first] = 0
                connectToBest(context, candidate, isStartup, isFromVipCache = true, networkContext = resolvedCtx)
                val leftovers = validResults.filter { it.first != candidate.first }
                if (leftovers.isNotEmpty()) {
                    NodeTesterManager.verifyAndCacheLeftovers(context.applicationContext, leftovers)
                }
                return true
            }
            verificationCandidates.forEach { recordVipFailure(it.first, it.second.remarks) }
        } else {
            val candidate = results.firstOrNull()
            if (candidate != null) {
                vipFailCounters[candidate.first] = 0
                connectToBest(context, candidate, isStartup, isFromVipCache = true, networkContext = resolvedCtx)
                val leftovers = validResults.filter { it.first != candidate.first }
                if (leftovers.isNotEmpty()) {
                    NodeTesterManager.verifyAndCacheLeftovers(context.applicationContext, leftovers)
                }
                return true
            }
        }
        
        if (!awgFirst && awgVipCandidates.isNotEmpty() &&
            tryConnectAwgCandidates(
                context,
                awgVipCandidates,
                isStartup,
                resolvedCtx,
                comparisonCandidates = filteredVipCandidates
            )
        ) return true

        GeekModeLogger.log("SmartConnect", "Top Cache: all valid servers failed")
        return false
    }

    

    private suspend fun connectToBest(
        context: Context,
        best: Triple<String, ProfileItem, Long>,
        isStartup: Boolean = false,
        isFromVipCache: Boolean = false,
        networkContext: com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext = AndroidEsapManager.resolveNetworkContext()
    ) {
        val subId = best.second.subscriptionId
        val esapCtx = networkContext
        val esapMode = AndroidEsapManager.resolveCurrentMode()
        val svcCount = if (esapMode == com.kiktor.v2whitelist.core.domain.esap.EsapMode.SERVICES) {
            ServiceCheckManager.loadServices().count { it.enabled }
        } else 0
        AndroidEsapManager.recordSmartConnectCandidate(
            guid = best.first,
            profile = best.second,
            alive = true,
            latencyMs = best.third,
            isExitNode = esapMode == com.kiktor.v2whitelist.core.domain.esap.EsapMode.EXIT_NODE,
            serviceCount = svcCount
        )
        AndroidEsapManager.flushSmartConnectReport(context, esapCtx, esapMode)

        val subName = if (subId.isNotEmpty()) MmkvManager.decodeSubscription(subId)?.remarks?.takeIf { it.isNotBlank() } else null
        val subSuffix = if (subName != null) " [$subName]" else ""
        val displayName = "${best.second.remarks}$subSuffix"
        GeekModeLogger.log("SmartConnect", "Smart Connect: Selected $displayName (${best.third}ms)")
        if (isFromVipCache) {
            sendStatus(context, context.getString(R.string.status_using_cached_server, displayName))
        } else {
            sendStatus(context, context.getString(R.string.status_connecting_to, displayName))
        }
        MmkvManager.setSelectServer(best.first)

        if (best.second.isAmneziaWg) {
            // Do not overwrite the last-known-good server before native tunnel and
            // YouTube/Telegram checks pass. An AWG profile can start its TUN and still
            // have no usable route on a restricted mobile network.
            GeekModeLogger.log(
                "SmartConnect",
                "SmartConnect: native AWG candidate ${best.second.remarks} selected; last-good and Top Cache promotion deferred until tunnel verification"
            )
        } else {
            // TCP/HTTP preflight only selects a candidate. Do not overwrite last-good
            // or Top Cache until the running Xray tunnel reaches both target services.
            GeekModeLogger.log(
                "SmartConnect",
                "SmartConnect: Xray candidate ${best.second.remarks} selected; last-good and Top Cache promotion deferred until tunnel verification"
            )
        }

        // Завершаем фазу сканирования до запуска/переключения сервиса, чтобы MSG_STATE_START_SUCCESS
        // сразу переключил главный экран в статус "Подключено"
        isScanning.set(false)
        NotificationManager.cancelScanningNotification(context)

        val isRunning = V2RayServiceManager.isRunning() || V2RayServiceManager.isKillswitchHoldActive()
        if (isRunning) {
            MessageUtil.sendMsg2Service(context, AppConfig.MSG_STATE_SWITCH_SERVER, "")
        } else {
            withContext(Dispatchers.Main) {
                V2RayServiceManager.startVService(context.applicationContext)
            }
        }
        
        if (isStartup) {
            val isAutoUpdateEnabled = MmkvManager.decodeSettingsBool(AppConfig.SUBSCRIPTION_AUTO_UPDATE, true)
            if (isAutoUpdateEnabled) {
                val allSubs = MmkvManager.decodeSubscriptions()
                val regularEnabledSubs = allSubs.filter {
                    it.subscription.enabled &&
                        !com.kiktor.v2whitelist.core.model.PersonalServersConfig.isPersonalServer(it.guid)
                }
                if (regularEnabledSubs.isNotEmpty()) {
                    val oldestUpdate = regularEnabledSubs.minOfOrNull { it.subscription.lastUpdated } ?: 0L
                    val intervalMins = MmkvManager.decodeSettingsString(
                        AppConfig.SUBSCRIPTION_AUTO_UPDATE_INTERVAL,
                        AppConfig.SUBSCRIPTION_DEFAULT_UPDATE_INTERVAL
                    )?.toLongOrNull()?.coerceAtLeast(15L) ?: 30L
                    val intervalMs = intervalMins * 60_000L

                    if (System.currentTimeMillis() - oldestUpdate >= intervalMs) {
                        // Не дёргаем обновление во время установки соединения (особенно на БС):
                        // ждём стабилизации VPN-туннеля и запускаем тихий фоновый воркер WorkManager.
                        CoroutineScope(Dispatchers.IO + kotlinx.coroutines.SupervisorJob()).launch {
                            try {
                                delay(12_000L)
                                if (!V2RayServiceManager.isRunning()) {
                                    return@launch
                                }
                                GeekModeLogger.log(
                                    "SmartConnect",
                                    "VPN активен: запуск отложенного фонового обновления подписок через SubscriptionUpdaterWorker"
                                )
                                SubscriptionHelper.syncRemoteDefaultsIfDue(context.applicationContext)
                                com.kiktor.v2whitelist.service.SubscriptionUpdaterWorker.runOnce(context.applicationContext)
                            } catch (e: Exception) {
                                GeekModeLogger.log("SmartConnect", "smartConnect: deferred worker trigger failed: $e")
                            }
                        }
                    }
                }
            }
        }
    }

    private fun hasComparableTargetServiceEndpoints(): Boolean {
        val services = ServiceCheckManager.loadServices()
        val youtube = services.firstOrNull { it.id.equals("youtube", ignoreCase = true) } ?: return false
        val telegram = services.firstOrNull { it.id.equals("telegram", ignoreCase = true) } ?: return false
        return youtube.enabled &&
            telegram.enabled &&
            youtube.url.trimEnd('/').equals("https://www.youtube.com/generate_204", ignoreCase = true) &&
            telegram.url.trimEnd('/').equals("https://web.telegram.org", ignoreCase = true)
    }

    private fun cachedTargetServiceLatency(guid: String): Long? {
        if (!hasComparableTargetServiceEndpoints()) return null
        val info = ServerListStore.getCachedInspection(guid) ?: return null
        val ageMs = System.currentTimeMillis() - info.testedAtMs
        if (!info.alive || info.testedAtMs <= 0L || ageMs !in 0L..300_000L) return null

        fun findService(key: String): com.kiktor.v2whitelist.core.model.inspection.ServiceProbeStatus? =
            info.services.firstOrNull {
                it.id.equals(key, ignoreCase = true) ||
                    it.name.contains(key, ignoreCase = true)
            }?.takeIf { it.success && it.latencyMs > 0L }

        val youtube = findService("youtube") ?: return null
        val telegram = findService("telegram") ?: return null
        return maxOf(youtube.latencyMs, telegram.latencyMs)
    }

    /**
     * Compare only fresh measurements of the same two target services.
     * If either protocol lacks comparable data, test AWG first rather than guessing.
     */
    private fun shouldTryAwgBeforeProxy(candidates: List<Pair<String, ProfileItem>>): Boolean {
        if (!MmkvManager.decodeSettingsBool(AppConfig.PREF_AWG_FALLBACK_ENABLED, true)) return false
        if (FullScanManager.isEndpointCheckActive()) return false

        val awg = candidates.filter { it.second.isAmneziaWg }
        val proxy = candidates.filterNot { it.second.isAmneziaWg }
        if (awg.isEmpty()) return false

        val awgBest = awg.mapNotNull { cachedTargetServiceLatency(it.first) }.minOrNull()
        val proxyBest = proxy.mapNotNull { cachedTargetServiceLatency(it.first) }.minOrNull()
        return if (awgBest != null && proxyBest != null) {
            awgBest <= proxyBest
        } else {
            true
        }
    }

    private suspend fun tryConnectAwgCandidates(
        context: Context,
        candidates: List<Pair<String, ProfileItem>>,
        isStartup: Boolean,
        networkContext: com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext,
        comparisonCandidates: List<Pair<String, ProfileItem>> = candidates
    ): Boolean {
        if (!MmkvManager.decodeSettingsBool(AppConfig.PREF_AWG_FALLBACK_ENABLED, true)) {
            GeekModeLogger.log("SmartConnect", "Native AmneziaWG candidate is disabled in settings")
            return false
        }
        if (networkContext == com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext.WHITELIST) {
            // Native WireGuard/AWG commonly cannot establish UDP tunnels on strict
            // carrier allowlists. Do not spend up to 22s per profile before trying
            // the Xray subscriptions that are actually intended for this network mode.
            GeekModeLogger.log(
                "SmartConnect",
                "Native AWG candidates skipped: physical network is in whitelist-only mode"
            )
            return false
        }
        if (FullScanManager.isEndpointCheckActive()) {
            GeekModeLogger.log("SmartConnect", "Native AWG candidates are skipped because a custom exit node is configured")
            return false
        }
        val awgCandidates = candidates.filter { it.second.isAmneziaWg }
        if (awgCandidates.isEmpty()) return false
        if (VpnService.prepare(context) != null) {
            GeekModeLogger.log("SmartConnect", "AWG candidate check skipped: VPN permission has not been granted")
            return false
        }

        // Native AWG probes replace the currently selected tunnel. Preserve the
        // previous working route so a failed/slow AWG candidate cannot strand the
        // user offline before the Xray pool gets its turn.
        val previousSelectedGuid = MmkvManager.getSelectServer()
        val previousLastGoodGuid = MmkvManager.getValidLastServer()
        val hadActiveTunnel = V2RayServiceManager.isRunning()

        suspend fun restorePreviousTunnelAfterAwgProbe(reason: String, candidateGuid: String) {
            V2RayServiceManager.stopVService(context.applicationContext)
            delay(500L)
            val previousGuid = sequenceOf(previousLastGoodGuid, previousSelectedGuid)
                .filterNotNull()
                .firstOrNull { it != candidateGuid && MmkvManager.decodeServerConfig(it) != null }
            if (hadActiveTunnel && previousGuid != null) {
                MmkvManager.setSelectServer(previousGuid)
                V2RayServiceManager.startVService(context.applicationContext, previousGuid)
                val restored = withTimeoutOrNull(8_000L) {
                    while (!V2RayServiceManager.isRunning()) delay(200L)
                    true
                } == true
                GeekModeLogger.log(
                    "SmartConnect",
                    "Restored previous tunnel after AWG probe ($reason): $previousGuid, serviceRunning=$restored"
                )
            } else {
                GeekModeLogger.log(
                    "SmartConnect",
                    "No distinct previous tunnel to restore after AWG probe ($reason)"
                )
            }
        }

        for ((guid, profile) in awgCandidates.take(2)) {
            GeekModeLogger.log("SmartConnect", "Testing native AmneziaWG candidate: ${profile.remarks}")
            sendStatus(context, context.getString(R.string.status_connecting_to, profile.remarks))
            MmkvManager.encodeSettings(AppConfig.PREF_AWG_PROBE_RESULT, "pending:$guid")
            connectToBest(
                context,
                Triple(guid, profile, 0L),
                isStartup = isStartup,
                networkContext = networkContext
            )
            // connectToBest ends the scan phase before starting the VPN service.
            // Keep the global scan lock while the native AWG probe is still pending.
            isScanning.set(true)

            val connected = withTimeoutOrNull(22_000L) {
                while (true) {
                    val state = MmkvManager.decodeSettingsString(AppConfig.PREF_AWG_PROBE_RESULT).orEmpty()
                    if (state == "failed:$guid") return@withTimeoutOrNull false
                    if (state == "success:$guid" && V2RayServiceManager.isRunning()) {
                        return@withTimeoutOrNull true
                    }
                    delay(250L)
                }
                false
            } ?: false

            if (connected) {
                val awgLatency = cachedTargetServiceLatency(guid)
                val bestProxyLatency = comparisonCandidates
                    .asSequence()
                    .filterNot { it.second.isAmneziaWg }
                    .mapNotNull { cachedTargetServiceLatency(it.first) }
                    .minOrNull()

                if (awgLatency != null && bestProxyLatency != null && awgLatency > bestProxyLatency) {
                    GeekModeLogger.log(
                        "SmartConnect",
                        "AWG candidate ${profile.remarks} passed services but is slower " +
                            "(${awgLatency}ms vs proxy ${bestProxyLatency}ms); keeping proxy pool eligible"
                    )
                    restorePreviousTunnelAfterAwgProbe("slower-than-proxy", guid)
                    continue
                }

                MmkvManager.saveLastConnectedServer(guid)
                MmkvManager.addVipServer(guid)
                MmkvManager.recordSuccessfulSubscription(profile.subscriptionId)
                GeekModeLogger.log(
                    "SmartConnect",
                    "Native AmneziaWG candidate passed tunnel and target-service checks: ${profile.remarks} (${awgLatency ?: -1}ms); promoted to last-good and Top Cache"
                )
                return true
            }

            GeekModeLogger.log("SmartConnect", "Native AmneziaWG candidate failed: ${profile.remarks}")
            markServerFailed(guid)
            restorePreviousTunnelAfterAwgProbe("candidate-failed", guid)
        }
        return false
    }

    /**
     * Scan one AWG profile through the real native tunnel for Full Scan.
     * This is deliberately allowed only when no VPN is currently active, because
     * Android exposes one active VpnService/TUN route at a time.
     */
    suspend fun scanAwgProfileForFullScan(
        context: Context,
        guid: String,
        shouldCancel: () -> Boolean = { false }
    ): com.kiktor.v2whitelist.core.model.inspection.ServerInspectionInfo? = withContext(Dispatchers.IO) {
            val profile = ServerListStore.getCachedProfile(guid) ?: MmkvManager.decodeServerConfig(guid)
                ?: return@withContext null
            if (!profile.isAmneziaWg ||
                !MmkvManager.decodeSettingsBool(AppConfig.PREF_AWG_FALLBACK_ENABLED, true) ||
                VpnService.prepare(context) != null ||
                V2RayServiceManager.isRunning() ||
                NetworkManager.isSystemVpnTransport(context)
            ) {
                return@withContext null
            }
            if (!isScanning.compareAndSet(false, true)) return@withContext null

            val probeStartedAt = System.currentTimeMillis()
            val previousSelectedGuid = MmkvManager.getSelectServer()
            try {
                sendStatus(context, context.getString(R.string.status_full_scan_awg, profile.remarks))
                MmkvManager.encodeSettings(AppConfig.PREF_AWG_PROBE_RESULT, "pending:$guid")
                V2RayServiceManager.startVService(context.applicationContext, guid)

                val passed = withTimeoutOrNull(45_000L) {
                    while (true) {
                        if (shouldCancel()) return@withTimeoutOrNull false
                        val state = MmkvManager.decodeSettingsString(AppConfig.PREF_AWG_PROBE_RESULT).orEmpty()
                        if (state == "failed:$guid") return@withTimeoutOrNull false
                        if (state == "success:$guid" && V2RayServiceManager.isRunning()) {
                            return@withTimeoutOrNull true
                        }
                        delay(200L)
                    }
                    false
                } ?: false

                val freshInspection = ServerListStore.getCachedInspection(guid)
                    ?.takeIf { it.testedAtMs >= probeStartedAt }
                if (freshInspection != null) {
                    freshInspection
                } else {
                    com.kiktor.v2whitelist.core.model.inspection.ServerInspectionInfo(
                        alive = false,
                        error = if (passed) {
                            "AWG service check completed without a persisted result"
                        } else {
                            "AWG tunnel startup or target-service check timed out"
                        },
                        testedAtMs = System.currentTimeMillis()
                    )
                }
            } finally {
                if (V2RayServiceManager.isRunning() || NetworkManager.isSystemVpnTransport(context)) {
                    V2RayServiceManager.stopVService(context.applicationContext)
                }
                withTimeoutOrNull(5_000L) {
                    while (V2RayServiceManager.isRunning() || NetworkManager.isSystemVpnTransport(context)) {
                        delay(100L)
                    }
                }
                if (previousSelectedGuid != null) {
                    MmkvManager.setSelectServer(previousSelectedGuid)
                } else {
                    MmkvManager.clearSelectServer()
                }
                isScanning.set(false)
            }
        }

    /**
     * Logic for "Smart Connect" - filter, sort by RealPing, and connect to best.
     */
    suspend fun smartConnect(context: Context): Boolean = withContext(Dispatchers.IO) {
        if (FullScanManager.state.value.isScanning) {
            GeekModeLogger.log("SmartConnect", "smartConnect: full scan owns the VPN route; request ignored")
            return@withContext false
        }
        if (!isScanning.compareAndSet(false, true)) {
            GeekModeLogger.log("SmartConnect", "smartConnect: already scanning, ignoring duplicate call")
            return@withContext false
        }
        val testingMsg = context.getString(R.string.status_testing_servers)
        NotificationManager.showScanningNotification(context, testingMsg)
        sendStatus(context, testingMsg)
        var activeEsapCtx = AndroidEsapManager.resolveNetworkContext()
        var activeEsapMode = AndroidEsapManager.resolveCurrentMode()
        try {
            PersonalServersManager.sanitizeExitNode()
            // Ждем появления интернета (dzen.ru) перед тем, как трогать кэш и удалять мертвые серверы
            NetworkManager.waitForInternet(context)

            // ── Приоритет личных серверов (Personal Servers) ──────────────────────────
            val personalConfig = PersonalServersManager.getConfig()
            if (personalConfig.enabled) {
                val personalCandidates = PersonalServersManager.getPersonalServers()
                val isWifi = NetworkManager.isWifiActive(context)
                val isCellular = NetworkManager.isCellularActive(context)
                val isBsJamming = NetworkManager.checkInternetStatus() == 1

                val decision = com.kiktor.v2whitelist.core.domain.personal.PersonalServerEvaluator.evaluate(
                    config = personalConfig,
                    isWifi = isWifi,
                    isCellular = isCellular,
                    isBsJamming = isBsJamming,
                    allPersonalCandidates = personalCandidates
                )

                when (decision) {
                    is com.kiktor.v2whitelist.core.domain.personal.PersonalConnectDecision.ConnectPersonalDirect -> {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: Direct connect to ${decision.profile.remarks}")
                        sendStatus(context, context.getString(R.string.status_connecting_to, decision.profile.remarks))
                        connectToBest(context, Triple(decision.guid, decision.profile, 0L), isStartup = true)
                        NotificationManager.cancelFailoverNotification()
                        return@withContext true
                    }
                    is com.kiktor.v2whitelist.core.domain.personal.PersonalConnectDecision.ScanPersonalPool -> {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: Scanning personal pool of ${decision.candidates.size} servers")
                        sendStatus(context, context.getString(R.string.status_personal_scanning))
                        val results = NodeTesterManager.testServers(
                            context,
                            decision.candidates,
                            totalTimeoutMs = 10000L,
                            perServerTimeoutMs = 4000L
                        )
                        val valid = results.filter { it.third < Long.MAX_VALUE }
                        val bestPersonal = results.firstOrNull()
                        if (bestPersonal != null) {
                            GeekModeLogger.log("SmartConnect", "PersonalServers: Found working personal server: ${bestPersonal.second.remarks}")
                            connectToBest(context, bestPersonal, isStartup = true)
                            NotificationManager.cancelFailoverNotification()
                            return@withContext true
                        }
                        GeekModeLogger.log("SmartConnect", "PersonalServers: All personal servers failed")
                        if (!personalConfig.fallbackToPublicOnFailure) {
                            sendStatus(context, context.getString(R.string.status_personal_all_failed))
                            return@withContext false
                        }
                        sendStatus(context, context.getString(R.string.status_personal_failed_fallback))
                        // Продолжаем к публичному пулу ниже
                    }
                    is com.kiktor.v2whitelist.core.domain.personal.PersonalConnectDecision.DirectNoVpn -> {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: Rule specifies DirectNoVpn")
                        return@withContext false
                    }
                    is com.kiktor.v2whitelist.core.domain.personal.PersonalConnectDecision.UsePublicSubscriptions -> {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: ${decision.reason}")
                        // Продолжаем к публичному пулу ниже
                    }
                }
            }

            // In AUTO mode, do not start a tunnel when both target services are
            // already reachable over the physical network.
            if (SubscriptionHelper.getCurrentScenario() == com.kiktor.v2whitelist.core.model.AppScenario.AUTO &&
                MmkvManager.decodeSettingsBool(AppConfig.PREF_AUTO_DIRECT_DISCONNECT, true) &&
                DirectServiceProbe.areYoutubeAndTelegramReachable(context)
            ) {
                GeekModeLogger.log("SmartConnect", "YouTube and Telegram are reachable directly; VPN is not needed")
                sendStatus(context, context.getString(R.string.status_direct_access_available))
                if (V2RayServiceManager.isRunning() || V2RayServiceManager.isKillswitchHoldActive()) {
                    V2RayServiceManager.stopVService(context.applicationContext)
                }
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            // Проверяем состояние интернета до VIP-кэша, чтобы и Fast Path знал актуальный БС/ЧС контекст
            val internetStatus = NetworkManager.checkInternetStatus()
            val esapCtx = AndroidEsapManager.resolveNetworkContext(internetStatus)
            val esapMode = AndroidEsapManager.resolveCurrentMode()
            activeEsapCtx = esapCtx
            activeEsapMode = esapMode

            // ── Быстрый путь: кэш проверенных VIP-серверов ──────────────────────────────
            if (checkVipCacheAndConnect(context, isStartup = true, networkContext = esapCtx, internetStatus = internetStatus)) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            // ── Полный SmartConnect ────────────────────────────────────────────────
            when (internetStatus) {
                0 -> {
                    GeekModeLogger.log("SmartConnect", "SmartConnect: internet is available")
                    sendStatus(context, context.getString(R.string.status_testing_servers))
                }
                1 -> {
                    GeekModeLogger.log("SmartConnect", "SmartConnect: internet is jammed (only local resources available)")
                    sendStatus(context, context.getString(R.string.status_jamming_detected))
                }
                else -> {
                    GeekModeLogger.log("SmartConnect", "SmartConnect: no internet connection")
                    sendStatus(context, context.getString(R.string.status_no_internet))
                }
            }

            SubscriptionHelper.checkAndSetupSubscription(context)
            val allServers = MmkvManager.decodeServerList()
            AndroidEsapManager.startSmartConnectBatch()
            val filteredServers = AndroidEsapManager.rankCandidates(
                context = context,
                candidates = filterServers(allServers, overrideInternetStatus = internetStatus),
                networkContext = esapCtx,
                mode = esapMode
            )
            // Preserve the ESAP ranking inside each history tier while trying the
            // latest successful subscription before older successful subscriptions.
            val lastSuccessfulGuid = MmkvManager.getValidLastServer()
            val recentSubscriptionOrder = MmkvManager.getRecentSuccessfulSubscriptions()
                .withIndex().associate { it.value to it.index }
            val prioritizedServers = filteredServers.sortedBy { (guid, profile) ->
                when {
                    guid == lastSuccessfulGuid -> -2
                    recentSubscriptionOrder.containsKey(profile.subscriptionId) ->
                        recentSubscriptionOrder[profile.subscriptionId]!! - 1
                    else -> Int.MAX_VALUE
                }
            }


            if (filteredServers.isEmpty()) {
                GeekModeLogger.log("SmartConnect", "No eligible servers in current pool; entering subscription recovery")
                return@withContext refreshSubscriptionsAndRetry(context, internetStatus, esapCtx, esapMode)
            }
            // Prefer the protocol with the better fresh YouTube+Telegram measurements.
            // When comparable data is missing, test AWG first and verify it through its native tunnel.
            val awgFirst = shouldTryAwgBeforeProxy(prioritizedServers)
            if (awgFirst && tryConnectAwgCandidates(context, prioritizedServers, true, esapCtx)) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            val proxyServers = prioritizedServers.filterNot { it.second.isAmneziaWg }
            if (proxyServers.isEmpty()) {
                if (!awgFirst && tryConnectAwgCandidates(context, prioritizedServers, true, esapCtx)) {
                    NotificationManager.cancelFailoverNotification()
                    return@withContext true
                }
                return@withContext refreshSubscriptionsAndRetry(context, internetStatus, esapCtx, esapMode)
            }

            if (MmkvManager.isV2wCoreEnabled()) {
                val v2wSuccess = V2WScannerEngine.runV2WCoreScan(
                    context,
                    proxyServers,
                    isStartup = true,
                    internetStatus = internetStatus,
                    sendStatus = { status -> sendStatus(context, status) },
                    connectToBest = { candidate, startup -> connectToBest(context, candidate, startup, networkContext = esapCtx) }
                )
                if (v2wSuccess) {
                    return@withContext true
                }
                // Smart Connect must never strand the user because the optional
                // v2w-core scanner failed. Always retain the classic Xray verifier
                // as a safety net, regardless of the experimental fallback toggle.
                GeekModeLogger.log("SmartConnect", "v2w-core found no working servers; using classic scanner fallback")
                sendStatus(context, context.getString(R.string.status_v2w_fallback_to_classic))
            }

            val chunkedServers = buildProportionalChunks(proxyServers)
            var best: Triple<String, ProfileItem, Long>? = null
            var deferredCacheCandidates: List<Triple<String, ProfileItem, Long>> = emptyList()
            val profileCheckEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)

            for ((index, chunk) in chunkedServers.withIndex()) {
                GeekModeLogger.log("SmartConnect", "Starting Smart Connect for chunk ${index + 1}/${chunkedServers.size} (${chunk.size} servers)")
                // Обновляем статус "тестируем" только если интернет в норме.
                // При "глушат" (1) и "нет интернета" (2) строки уже говорят "ищём серверы" —
                // перезаписывать их бессмысленно, иначе пользователь не увидит важный контекст.
                if (internetStatus == 0) {
                    sendStatus(context, context.getString(R.string.status_testing_servers))
                }

                val results = NodeTesterManager.testServers(
                    context = context,
                    servers = chunk,
                    tcpPrecheckTimeoutMs = 1200,
                    retryOnTcpTimeout = false,
                    maxInconclusiveTimeouts = minOf(3, chunk.size)
                )

                if (profileCheckEnabled) {
                    val measuredCandidates = results.filter { it.third < Long.MAX_VALUE }
                    // If generic HTTP 204 latency probes fail, still test a small ranked
                    // sample through the actual service verifier instead of reporting 0 servers.
                    val serviceFallbackCandidates = results.asSequence()
                        .filter { it.third == Long.MAX_VALUE }
                        .take(3)
                        .toList()
                    // Reserve one verification slot for a TCP-inconclusive profile:
                    // a generic 204 probe can fail even when YouTube/Telegram work.
                    val candidatesToVerify = measuredCandidates.take(2) + serviceFallbackCandidates.take(1)
                    GeekModeLogger.log(
                        "SmartConnect",
                        "Verification queue: measured=${measuredCandidates.size}, service-fallback=${serviceFallbackCandidates.size}"
                    )
                    best = findFirstVerifiedCandidate(context, candidatesToVerify)
                    if (best == null && internetStatus == 0) {
                        sendStatus(context, context.getString(R.string.status_profile_check_failed))
                    }
                } else {
                    best = results.firstOrNull()
                }

                if (best != null) {
                    deferredCacheCandidates = results.filter { it.first != best.first && it.third < Long.MAX_VALUE }
                    break // Found a working server, stop testing other chunks
                }
                GeekModeLogger.log("SmartConnect", "No working server found in chunk ${index + 1}, moving to next chunk...")
            }

            if (best != null) {
                connectToBest(context, best, isStartup = true, networkContext = esapCtx)
                if (deferredCacheCandidates.isNotEmpty()) {
                    NodeTesterManager.verifyAndCacheLeftovers(context.applicationContext, deferredCacheCandidates)
                }
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            val customEndpointEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_CUSTOM_ENDPOINT_ENABLED, false)
            val endpointUrl = MmkvManager.decodeSettingsString(AppConfig.PREF_CUSTOM_ENDPOINT_URL)
            if (customEndpointEnabled && !endpointUrl.isNullOrBlank() && proxyServers.isNotEmpty()) {
                val testCandidate = proxyServers.first()
                val worksDirectly = NodeTesterManager.verifyProfile(context, testCandidate.first, showStatus = false, ignoreCustomEndpoint = true)
                if (worksDirectly) {
                    val endpointProfile = AngConfigManager.identifyConfigType(endpointUrl)
                    val endpointName = endpointProfile?.remarks?.takeIf { it.isNotBlank() } ?: "Конечный узел"
                    GeekModeLogger.log("SmartConnect", "⚠️ Servers work directly, but Custom Endpoint ($endpointName) is DOWN!")
                    sendStatus(context, "⚠️ Конечный узел ($endpointName) не отвечает")
                    return@withContext false
                }
            }

            if (!awgFirst && tryConnectAwgCandidates(context, filteredServers, true, esapCtx)) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            GeekModeLogger.log("SmartConnect", "No native AWG or Xray candidate passed target-service checks; entering subscription recovery")
            return@withContext refreshSubscriptionsAndRetry(context, internetStatus, esapCtx, esapMode)
        } finally {
            AndroidEsapManager.flushSmartConnectReport(context, activeEsapCtx, activeEsapMode)
            isScanning.set(false)
            NotificationManager.cancelScanningNotification(context)
        }
    }

    /**
     * Switches to the next best server.
     */
    suspend fun switchServer(
        context: Context,
        networkContext: com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext? = null,
        isFailover: Boolean = false
    ): Boolean = withContext(Dispatchers.IO) {
        if (FullScanManager.state.value.isScanning) {
            GeekModeLogger.log("SmartConnect", "switchServer: full scan owns the VPN route; request ignored")
            return@withContext false
        }
        if (!isScanning.compareAndSet(false, true)) {
            GeekModeLogger.log("SmartConnect", "switchServer: already scanning, ignoring duplicate call")
            return@withContext false
        }
        val switchingMsg = context.getString(R.string.status_switching_server)
        var activeEsapCtx = AndroidEsapManager.resolveNetworkContext()
        var activeEsapMode = AndroidEsapManager.resolveCurrentMode()
        try {
            PersonalServersManager.sanitizeExitNode()
            val currentGuid = MmkvManager.getSelectServer()
            val currentProfile = currentGuid?.let { MmkvManager.decodeServerConfig(it) }
            val isCurrentPersonal = currentProfile != null && com.kiktor.v2whitelist.core.model.PersonalServersConfig.isPersonalServer(currentProfile.subscriptionId)

            if (!isCurrentPersonal && AndroidMultiTunnelManager.isActive()) {
                val instantSlot = AndroidMultiTunnelManager.tryInstantFailover(if (isFailover) "failover" else "manual_switch")
                if (instantSlot != null) {
                    GeekModeLogger.log("MultiTunnel", "Manual instant switch -> ${instantSlot.chainTag} (${instantSlot.serverRemarks})")
                    AndroidEsapManager.onSessionEnded(context, endedByFailure = isFailover)
                    sendStatus(context, context.getString(R.string.status_connecting_to, instantSlot.serverRemarks))
                    V2RayServiceManager.updateActiveServerForMultiTunnel(instantSlot.serverGuid)
                    NotificationManager.cancelFailoverNotification()
                    return@withContext true
                }
            } else if (!isCurrentPersonal && V2RayServiceManager.isRunning() && AndroidMultiTunnelManager.hasReadyStandbyCrossProcess()) {
                val switchedViaIpc = requestMultiTunnelSwitchViaIpc(context)
                if (switchedViaIpc) {
                    val newGuid = MmkvManager.getSelectServer()
                    val newRemarks = newGuid?.let { MmkvManager.decodeServerConfig(it)?.remarks }.orEmpty()
                    GeekModeLogger.log("MultiTunnel", "Manual IPC instant switch succeeded -> $newRemarks")
                    if (newRemarks.isNotBlank()) {
                        sendStatus(context, context.getString(R.string.status_connecting_to, newRemarks))
                    }
                    NotificationManager.cancelFailoverNotification()
                    return@withContext true
                }
            }

            if (!isCurrentPersonal && !currentGuid.isNullOrBlank()) {
                if (isFailover) {
                    markServerFailed(currentGuid)
                } else {
                    switchCooldown.markManualSwitch(currentGuid)
                }
            }

            NotificationManager.showScanningNotification(context, switchingMsg)
            sendStatus(context, switchingMsg)

            // В обычном режиме само приложение уже исключено через addDisallowedApplication(selfPackageName),
            // поэтому сканируем в фоне без остановки активного VPN (hot-swap после выбора нового узла).
            // Останавливаем VPN до сканирования только при Android Lockdown без Killswitch.
            val isLockdown = MmkvManager.decodeSettingsBool(AppConfig.PREF_VPN_LOCKDOWN_ACTIVE, false)
            val isKillswitch = MmkvManager.decodeSettingsBool(AppConfig.PREF_VPN_KILLSWITCH, false)
            if (isLockdown && !isKillswitch && V2RayServiceManager.isRunning()) {
                GeekModeLogger.log("SmartConnect", "switchServer: stopping Lockdown VPN before scanning")
                V2RayServiceManager.stopVService(context.applicationContext)
                delay(300L)
            }

            // ── Учет правил сети и приоритета серверов при смене сервера ────────────────
            val personalConfig = PersonalServersManager.getConfig()
            val isWifi = NetworkManager.isWifiActive(context)
            val currentRule = if (isWifi) personalConfig.wifiRule else personalConfig.cellularRule

            // Переключаемся среди личных серверов если:
            // 1) Личные сервера включены
            // 2) Текущий сервер является личным (пользователь хочет следующий личный узел!),
            //    ЛИБО правило сети разрешает/требует использовать личные серверы
            val shouldSwitchPersonal = personalConfig.enabled &&
                (isCurrentPersonal || (currentRule != NetworkBindingRule.USE_PUBLIC_SUBS &&
                    (currentRule == NetworkBindingRule.USE_PERSONAL_AUTO || currentRule == NetworkBindingRule.USE_PERSONAL_SELECTED)))

            if (shouldSwitchPersonal) {
                val personalCandidates = PersonalServersManager.getPersonalServers()
                val otherPersonalCandidates = personalCandidates.filter { it.first != currentGuid }

                if (otherPersonalCandidates.isNotEmpty()) {
                    GeekModeLogger.log("SmartConnect", "switchServer: Switching among ${otherPersonalCandidates.size} personal servers")
                    sendStatus(context, context.getString(R.string.status_personal_scanning))

                    val results = NodeTesterManager.testServers(
                        context,
                        otherPersonalCandidates,
                        totalTimeoutMs = 10000L,
                        perServerTimeoutMs = 4000L
                    )
                    val valid = results.filter { it.third < Long.MAX_VALUE }
                    val profileCheckEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)

                    var bestPersonal: Triple<String, ProfileItem, Long>? = null
                    if (profileCheckEnabled) {
                        // A failed generic HTTP probe does not mean the proxy is dead:
                        // verify a bounded TCP-live fallback sample against YouTube/Telegram.
                        val fallback = results.asSequence()
                            .filter { it.third == Long.MAX_VALUE }
                            .take(3)
                            .toList()
                        bestPersonal = findFirstVerifiedCandidate(context, (valid + fallback).take(6))
                    } else {
                        bestPersonal = results.firstOrNull()
                    }

                    if (bestPersonal != null) {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: Switched to next personal server: ${bestPersonal.second.remarks}")
                        PersonalServersManager.setSelectedServer(bestPersonal.first)
                        connectToBest(context, bestPersonal, isStartup = false)
                        NotificationManager.cancelFailoverNotification()
                        return@withContext true
                    }
                }

                // Если других доверенных серверов нет (или они не ответили), проверяем текущий доверенный сервер:
                // если он жив, НЕ переключаемся на публичные подписки!
                if (isCurrentPersonal && currentGuid != null && currentProfile != null) {
                    val currentAlive = NodeTesterManager.verifyProfile(context, currentGuid, showStatus = false, forceTargetServiceCheck = true)
                    if (currentAlive) {
                        GeekModeLogger.log("SmartConnect", "PersonalServers: Current personal server ${currentProfile.remarks} is alive and no other personal servers available; staying on it")
                        connectToBest(context, Triple(currentGuid, currentProfile, 0L), isStartup = false)
                        NotificationManager.cancelFailoverNotification()
                        return@withContext true
                    }
                }

                GeekModeLogger.log("SmartConnect", "PersonalServers: No working personal server found in switchServer")
                if (!personalConfig.fallbackToPublicOnFailure) {
                    sendStatus(context, context.getString(R.string.status_personal_all_failed))
                    return@withContext false
                }
                sendStatus(context, context.getString(R.string.status_personal_failed_fallback))
                // Продолжаем ниже к публичным серверам только если ВСЕ доверенные серверы реально недоступны
            }

            if (SubscriptionHelper.getCurrentScenario() == com.kiktor.v2whitelist.core.model.AppScenario.AUTO &&
                MmkvManager.decodeSettingsBool(AppConfig.PREF_AUTO_DIRECT_DISCONNECT, true) &&
                DirectServiceProbe.areYoutubeAndTelegramReachable(context)
            ) {
                GeekModeLogger.log("SmartConnect", "Direct access restored for YouTube and Telegram; stopping VPN")
                sendStatus(context, context.getString(R.string.status_direct_access_available))
                V2RayServiceManager.stopVService(context.applicationContext)
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            val allServers = MmkvManager.decodeServerList()
            val esapCtx = when {
                networkContext != null -> {
                    AndroidEsapManager.setNetworkContext(networkContext)
                    networkContext
                }
                V2RayServiceManager.isRunning() -> {
                    val physicalState = SmartFailoverManager.arbitratePhysicalNetwork(context)
                    AndroidEsapManager.resolveFromPhysicalState(physicalState)
                }
                else -> {
                    val switchInternetStatus = NetworkManager.checkInternetStatus()
                    AndroidEsapManager.resolveNetworkContext(switchInternetStatus)
                }
            }
            val switchInternetStatus = if (esapCtx == com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext.WHITELIST) 1 else 0
            val esapMode = AndroidEsapManager.resolveCurrentMode()
            activeEsapCtx = esapCtx
            activeEsapMode = esapMode
            AndroidEsapManager.startSmartConnectBatch()
            val filteredServers = AndroidEsapManager.rankCandidates(
                context = context,
                candidates = filterServers(allServers, excludeGuid = currentGuid, overrideInternetStatus = switchInternetStatus),
                networkContext = esapCtx,
                mode = esapMode
            )

            if (filteredServers.isEmpty()) {
                return@withContext false
            }
            // Use fresh target-service measurements when available; otherwise probe AWG first.
            val awgFirst = shouldTryAwgBeforeProxy(filteredServers)
            if (awgFirst && tryConnectAwgCandidates(context, filteredServers, false, esapCtx)) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            val proxyServers = filteredServers.filterNot { it.second.isAmneziaWg }
            if (proxyServers.isEmpty()) {
                if (!awgFirst && tryConnectAwgCandidates(context, filteredServers, false, esapCtx)) {
                    NotificationManager.cancelFailoverNotification()
                    return@withContext true
                }
                sendStatus(context, context.getString(R.string.status_no_servers))
                return@withContext false
            }

            val (freshCandidates, cooledCandidates) = switchCooldown.partitionWithFallback(
                candidates = proxyServers,
                guidSelector = { it.first },
                hardExcludeGuids = setOfNotNull(currentGuid)
            )
            val orderedPools = buildList {
                if (freshCandidates.isNotEmpty()) add(freshCandidates)
                if (cooledCandidates.isNotEmpty()) add(cooledCandidates)
            }

            // ── Быстрый путь: Топ-кэш (Auto Failover), сначала без серверов в cooldown ───
            if (checkVipCacheAndConnect(
                    context = context,
                    isStartup = false,
                    excludeGuid = currentGuid,
                    networkContext = esapCtx,
                    internetStatus = switchInternetStatus,
                    useSwitchCooldown = true,
                    allowCooledFallback = false
                )
            ) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            for ((poolIdx, pool) in orderedPools.withIndex()) {
                if (poolIdx > 0) {
                    GeekModeLogger.log(
                        "SmartConnect",
                        "switchServer: свежие кандидаты не подошли, пробуем ${pool.size} охлаждённых серверов"
                    )
                }

                if (MmkvManager.isV2wCoreEnabled()) {
                    val v2wSuccess = V2WScannerEngine.runV2WCoreScan(
                        context,
                        pool,
                        isStartup = false,
                        internetStatus = switchInternetStatus,
                        sendStatus = { status -> sendStatus(context, status) },
                        connectToBest = { candidate, startup -> connectToBest(context, candidate, startup, networkContext = esapCtx) }
                    )
                    if (v2wSuccess) {
                        return@withContext true
                    }
                    // The experimental scanner is never allowed to block failover.
                    // Continue immediately with the regular verifier for this pool.
                    GeekModeLogger.log("SmartConnect", "v2w-core found no working servers in switchToNextServer; using classic scanner fallback")
                    sendStatus(context, context.getString(R.string.status_v2w_fallback_to_classic))
                }

                sendStatus(context, context.getString(R.string.status_switching_server))

                val chunkedServers = buildProportionalChunks(pool)
                var nextBest: Triple<String, ProfileItem, Long>? = null
                var deferredCacheCandidates: List<Triple<String, ProfileItem, Long>> = emptyList()
                val profileCheckEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)

                for ((index, chunk) in chunkedServers.withIndex()) {
                    GeekModeLogger.log("SmartConnect", "Switching server: testing chunk ${index + 1}/${chunkedServers.size} (${chunk.size} servers)")
                    sendStatus(context, context.getString(R.string.status_testing_servers))

                    val results = NodeTesterManager.testServers(context, chunk)

                    if (profileCheckEnabled) {
                        val measured = results.filter { it.third < Long.MAX_VALUE }
                        val fallback = results.asSequence()
                            .filter { it.third == Long.MAX_VALUE }
                            .take(3)
                            .toList()
                        nextBest = findFirstVerifiedCandidate(context, measured.take(2) + fallback.take(1))
                    } else {
                        nextBest = results.firstOrNull()
                    }

                    if (nextBest != null) {
                        deferredCacheCandidates = results.filter { it.first != nextBest.first && it.third < Long.MAX_VALUE }
                        break
                    }
                    GeekModeLogger.log("SmartConnect", "No working server found in chunk ${index + 1}, moving to next chunk...")
                }

                if (nextBest != null) {
                    connectToBest(context, nextBest, isStartup = false, networkContext = esapCtx)
                    if (deferredCacheCandidates.isNotEmpty()) {
                        NodeTesterManager.verifyAndCacheLeftovers(context.applicationContext, deferredCacheCandidates)
                    }
                    NotificationManager.cancelFailoverNotification()
                    return@withContext true
                }
            }

            val customEndpointEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_CUSTOM_ENDPOINT_ENABLED, false)
            val endpointUrl = MmkvManager.decodeSettingsString(AppConfig.PREF_CUSTOM_ENDPOINT_URL)
            if (customEndpointEnabled && !endpointUrl.isNullOrBlank() && proxyServers.isNotEmpty()) {
                val testCandidate = proxyServers.first()
                val worksDirectly = NodeTesterManager.verifyProfile(context, testCandidate.first, showStatus = false, ignoreCustomEndpoint = true)
                if (worksDirectly) {
                    val endpointProfile = AngConfigManager.identifyConfigType(endpointUrl)
                    val endpointName = endpointProfile?.remarks?.takeIf { it.isNotBlank() } ?: "Конечный узел"
                    GeekModeLogger.log("SmartConnect", "switchServer: ⚠️ Servers work directly, but Custom Endpoint ($endpointName) is DOWN!")
                    sendStatus(context, "⚠️ Конечный узел ($endpointName) не отвечает")
                    return@withContext false
                }
            }

            if (!awgFirst && tryConnectAwgCandidates(context, filteredServers, false, esapCtx)) {
                NotificationManager.cancelFailoverNotification()
                return@withContext true
            }

            GeekModeLogger.log("SmartConnect", "switchServer: no native AWG or Xray candidate passed target-service checks")
            sendStatus(context, context.getString(R.string.status_no_servers))
            return@withContext false
        } finally {
            AndroidEsapManager.flushSmartConnectReport(context, activeEsapCtx, activeEsapMode)
            isScanning.set(false)
            NotificationManager.cancelScanningNotification(context)
        }
    }

    private suspend fun requestMultiTunnelSwitchViaIpc(context: Context): Boolean {
        val appCtx = context.applicationContext
        val deferred = CompletableDeferred<Boolean>()
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context?, intent: Intent?) {
                when (intent?.getIntExtra("key", 0)) {
                    AppConfig.MSG_STATE_START_SUCCESS -> deferred.complete(true)
                    AppConfig.MSG_MULTI_TUNNEL_SWITCH_FAILED -> deferred.complete(false)
                }
            }
        }
        return try {
            ContextCompat.registerReceiver(
                appCtx,
                receiver,
                IntentFilter(AppConfig.BROADCAST_ACTION_ACTIVITY),
                Utils.receiverFlags()
            )
            MessageUtil.sendMsg2Service(appCtx, AppConfig.MSG_MULTI_TUNNEL_SWITCH, "")
            withTimeoutOrNull(2000L) { deferred.await() } ?: false
        } catch (e: Exception) {
            Log.w(AppConfig.TAG, "requestMultiTunnelSwitchViaIpc failed: ${e.message}")
            false
        } finally {
            runCatching { appCtx.unregisterReceiver(receiver) }
        }
    }

    /**
     * Надежно проверяет, работает ли прокси на локальном порту (межпроцессная проверка)
     */
    fun isProxyRunning(port: Int): Boolean {
        if (port <= 0) return false
        return try {
            java.net.Socket().use { socket ->
                socket.connect(java.net.InetSocketAddress("127.0.0.1", port), 500)
                true
            }
        } catch (e: Exception) {
            false
        }
    }

    /**
     * If the blacklist/full-internet pool was exhausted, make one bounded pass over
     * whitelist-tagged subscriptions before spending time refreshing subscription URLs.
     * A failed or empty result falls through to the normal subscription refresh.
     */
    private suspend fun tryWhitelistPoolBeforeSubscriptionRefresh(
        context: Context,
        esapMode: com.kiktor.v2whitelist.core.domain.esap.EsapMode
    ): Boolean {
        val whitelistContext = com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext.WHITELIST
        val candidates = filterServers(
            MmkvManager.decodeServerList(),
            overrideInternetStatus = 1
        )
        val proxyPool = AndroidEsapManager.rankCandidates(
            context = context,
            candidates = candidates.filterNot { it.second.isAmneziaWg },
            networkContext = whitelistContext,
            mode = esapMode
        )
        if (proxyPool.isEmpty()) {
            GeekModeLogger.log("SmartConnect", "Recovery: whitelist pool is empty; proceeding to subscription refresh")
            return false
        }

        GeekModeLogger.log(
            "SmartConnect",
            "Recovery: blacklist pool failed; checking whitelist pool (${proxyPool.size} proxy candidates) before subscription refresh"
        )
        sendStatus(context, "Проверяю серверы БС перед обновлением подписок…")
        val batches = buildProportionalChunks(proxyPool)
        val profileCheck = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)
        for ((index, batch) in batches.withIndex()) {
            GeekModeLogger.log("SmartConnect", "Whitelist recovery batch ${index + 1}/${batches.size}: ${batch.size} candidates")
            val results = NodeTesterManager.testServers(
                context = context,
                servers = batch,
                totalTimeoutMs = 9000L,
                perServerTimeoutMs = 1800L,
                tcpPrecheckTimeoutMs = 1200,
                retryOnTcpTimeout = false,
                maxInconclusiveTimeouts = minOf(3, batch.size),
                stopAfterFastServer = true
            )
            val measured = results.filter { it.third < Long.MAX_VALUE }
            val fallback = if (profileCheck) {
                results.asSequence().filter { it.third == Long.MAX_VALUE }.take(3).toList()
            } else {
                emptyList()
            }
            val candidate = if (profileCheck) {
                findFirstVerifiedCandidate(context, measured.take(2) + fallback.take(1))
            } else {
                results.firstOrNull()
            }
            if (candidate != null) {
                GeekModeLogger.log("SmartConnect", "Recovery: whitelist candidate passed; connecting before subscription refresh")
                connectToBest(context, candidate, isStartup = true, networkContext = whitelistContext)
                NotificationManager.cancelFailoverNotification()
                return true
            }
        }
        GeekModeLogger.log("SmartConnect", "Recovery: whitelist pool also failed; proceeding to subscription refresh")
        return false
    }

    /**
     * Refresh subscriptions and retry the full candidate pool once after all current profiles fail.
     */
    private suspend fun refreshSubscriptionsAndRetry(
        context: Context,
        internetStatus: Int,
        networkContext: com.kiktor.v2whitelist.core.domain.esap.EsapNetworkContext,
        esapMode: com.kiktor.v2whitelist.core.domain.esap.EsapMode
    ): Boolean {
        val onlyViaVpn = MmkvManager.decodeSettingsBool(AppConfig.PREF_UPDATE_SUB_ONLY_VIA_VPN, false)
        if (internetStatus != 1 && tryWhitelistPoolBeforeSubscriptionRefresh(context, esapMode)) {
            return true
        }
        val beforeUpdates = MmkvManager.decodeSubscriptions().associate { it.guid to it.subscription.lastUpdated }
        sendStatus(context, "Рабочие серверы не найдены — обновляю подписки…")
        GeekModeLogger.log("SmartConnect", "Recovery: refreshing subscriptions after failed server scan (network=$internetStatus)")
        try {
            SubscriptionHelper.updateSubscription(context, isStartup = true, sequential = false, silent = false, forceYandexOnWhitelist = true)
        } catch (e: Exception) {
            GeekModeLogger.log("SmartConnect", "Recovery: standard subscription refresh failed: $e")
        }
        val standardUpdated = MmkvManager.decodeSubscriptions().any { item ->
            item.subscription.lastUpdated > (beforeUpdates[item.guid] ?: 0L)
        }
        // On ordinary/no-internet routes, run Yandex as a second independent transport
        // even when a standard mirror returned data: those imported nodes may still be dead.
        // On whitelist-only networks the forced Yandex pass above already ran.
        if (!onlyViaVpn && internetStatus != 1) {
            GeekModeLogger.log("SmartConnect", "Recovery: running independent Yandex subscription pass (standardUpdated=$standardUpdated)")
            try { YandexTranslateUpdater.updateAllViaYandex(context, isDebug = false, sequential = false) }
            catch (e: Exception) { GeekModeLogger.log("SmartConnect", "Recovery: Yandex fallback failed: $e") }
        }
        val refreshed = AndroidEsapManager.rankCandidates(
            context = context,
            candidates = filterServers(MmkvManager.decodeServerList(), overrideInternetStatus = internetStatus),
            networkContext = networkContext,
            mode = esapMode
        )
        if (refreshed.isEmpty()) {
            GeekModeLogger.log("SmartConnect", "Recovery: no eligible profiles after subscription refresh")
            sendStatus(context, context.getString(R.string.status_no_servers))
            return false
        }
        val awgFirst = shouldTryAwgBeforeProxy(refreshed)
        if (awgFirst && tryConnectAwgCandidates(context, refreshed, true, networkContext)) return true
        val proxyPool = refreshed.filterNot { it.second.isAmneziaWg }
        if (proxyPool.isNotEmpty()) {
            val batches = buildProportionalChunks(proxyPool)
            val profileCheck = MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)
            for ((index, batch) in batches.withIndex()) {
                GeekModeLogger.log("SmartConnect", "Recovery scan batch ${index + 1}/${batches.size}: ${batch.size} candidates")
                val results = NodeTesterManager.testServers(
                    context = context, servers = batch, totalTimeoutMs = 9000L, perServerTimeoutMs = 1800L,
                    tcpPrecheckTimeoutMs = 1200, retryOnTcpTimeout = false,
                    maxInconclusiveTimeouts = minOf(3, batch.size), stopAfterFastServer = true
                )
                val measured = results.filter { it.third < Long.MAX_VALUE }
                val fallback = if (profileCheck) {
                    results.asSequence().filter { it.third == Long.MAX_VALUE }.take(3).toList()
                } else {
                    emptyList()
                }
                val candidate = if (profileCheck) {
                    findFirstVerifiedCandidate(context, measured.take(2) + fallback.take(1))
                } else {
                    results.firstOrNull()
                }
                if (candidate != null) {
                    connectToBest(context, candidate, isStartup = true, networkContext = networkContext)
                    NotificationManager.cancelFailoverNotification()
                    return true
                }
            }
        }
        if (!awgFirst && tryConnectAwgCandidates(context, refreshed, true, networkContext)) return true
        GeekModeLogger.log("SmartConnect", "Recovery: refreshed subscriptions still contain no verified working profile")
        sendStatus(context, context.getString(R.string.status_no_servers))
        return false
    }

    private suspend fun findFirstVerifiedCandidate(
        context: Context,
        candidates: List<Triple<String, ProfileItem, Long>>,
        maxCandidates: Int = 3
    ): Triple<String, ProfileItem, Long>? = coroutineScope {
        // Never fan out across a dozen TCP-live fallbacks. Probe only the three best
        // ranked candidates in parallel, then stop as soon as one passes both target
        // service checks. This keeps the connection path bounded on weak mobile links.
        val queue = candidates.distinctBy { it.first }.take(maxCandidates.coerceIn(1, 3))
        if (queue.isEmpty()) return@coroutineScope null

        val winner = kotlinx.coroutines.CompletableDeferred<Triple<String, ProfileItem, Long>?>()
        val completed = java.util.concurrent.atomic.AtomicInteger(0)
        val jobs = queue.map { candidate ->
            launch(Dispatchers.IO) {
                val passed = withTimeoutOrNull(6_500L) {
                    NodeTesterManager.verifyProfile(
                        context = context,
                        guid = candidate.first,
                        showStatus = false,
                        forceTargetServiceCheck = true,
                        skipSpeedTest = true
                    )
                } ?: false
                if (passed) winner.complete(candidate)
                if (completed.incrementAndGet() == queue.size) winner.complete(null)
            }
        }
        try {
            winner.await()
        } finally {
            jobs.forEach { it.cancel() }
        }
    }

    private fun buildProportionalChunks(servers: List<Pair<String, ProfileItem>>): List<List<Pair<String, ProfileItem>>> {
        return ChunkingHelper.buildProportionalChunks(servers)
    }


}
