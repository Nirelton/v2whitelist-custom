package com.kiktor.v2whitelist.handler

import android.app.Service
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.util.Log
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.util.MessageUtil
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Умный Auto-Failover с пассивным отслеживанием аномалий трафика.
 *
 * Режимы работы:
 * - Heartbeat: периодическая HTTP-проверка туннеля (каждые N секунд)
 * - Smart Stall Detection: пассивный мониторинг трафика раз в секунду через [onTrafficSample]
 *   Если есть исходящий трафик (> 1.5 KB/s) но входящий упал ниже порога → экспресс-проверка → failover
 *
 * Не использует квантинование — просто выбирает следующий сервер из VIP кэша или списка.
 */
object SmartFailoverManager {

    typealias PhysicalNetworkState = com.kiktor.v2whitelist.core.domain.failover.PhysicalNetworkState

    private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private var monitorJob: Job? = null
    private var standbyScanJob: Job? = null
    private var killswitchRecoveryJob: Job? = null
    private val standbyFailureCounts = java.util.concurrent.ConcurrentHashMap<String, Int>()

    private val isProbing = AtomicBoolean(false)
    private val isSwitching = AtomicBoolean(false)
    private var stallDetector: com.kiktor.v2whitelist.core.domain.failover.TrafficStallDetector? = null

    @Volatile
    private var isMonitoring = false

    @Volatile
    private var activeService: Service? = null

    @Volatile
    private var lastWakeupCheckMs = 0L

    private val _isPhysicalNetworkOffline = MutableStateFlow(false)
    val isPhysicalNetworkOffline: StateFlow<Boolean> = _isPhysicalNetworkOffline

    private var appContext: Context? = null
    private var networkCallback: ConnectivityManager.NetworkCallback? = null
    private var networkCheckJob: Job? = null
    private var offlineRecoveryJob: Job? = null

    @Volatile
    private var lastRefreshTimeMs = 0L

    private fun updatePhysicalOfflineState(offline: Boolean) {
        if (_isPhysicalNetworkOffline.value != offline) {
            _isPhysicalNetworkOffline.value = offline
            NotificationManager.setNetworkOfflineState(offline)
        }
        if (offline) {
            startOfflineRecoveryPoller()
        } else {
            offlineRecoveryJob?.cancel()
            offlineRecoveryJob = null
        }
    }

    private fun startOfflineRecoveryPoller() {
        if (offlineRecoveryJob?.isActive == true) return
        val ctx = appContext ?: return
        offlineRecoveryJob = scope.launch {
            while (isActive && _isPhysicalNetworkOffline.value && V2RayServiceManager.isRunning()) {
                delay(6_000L)
                if (!isActive || !_isPhysicalNetworkOffline.value || !V2RayServiceManager.isRunning()) break
                val state = arbitratePhysicalNetwork(ctx)
                if (state != PhysicalNetworkState.NO_INTERNET) {
                    GeekModeLogger.log("Failover", "Offline recovery poller: physical network restored ($state)")
                    updatePhysicalOfflineState(false)
                    triggerWakeupCheck(activeService, "OFFLINE_RECOVERED")
                    break
                }
            }
        }
    }

    private fun schedulePhysicalNetworkCheck(context: Context, delayMs: Long = 600L, triggerWakeupOnOnline: Boolean = false) {
        networkCheckJob?.cancel()
        networkCheckJob = scope.launch {
            delay(delayMs)
            if (!isActive || (!V2RayServiceManager.isRunning() && !V2RayServiceManager.isKillswitchHoldActive())) return@launch
            val wasOffline = _isPhysicalNetworkOffline.value
            val state = arbitratePhysicalNetwork(context)
            val isOffline = state == PhysicalNetworkState.NO_INTERNET
            updatePhysicalOfflineState(isOffline)
            if (!isOffline && (wasOffline || triggerWakeupOnOnline)) {
                triggerWakeupCheck(activeService, "NETWORK_AVAILABLE")
            }
        }
    }

    private fun startPhysicalNetworkObserver(context: Context) {
        stopPhysicalNetworkObserver()
        val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return
        val request = NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                val caps = cm.getNetworkCapabilities(network)
                if (caps?.hasTransport(NetworkCapabilities.TRANSPORT_VPN) == true) return
                schedulePhysicalNetworkCheck(context, 600L, triggerWakeupOnOnline = true)
            }

            override fun onLost(network: Network) {
                schedulePhysicalNetworkCheck(context, 600L, triggerWakeupOnOnline = false)
            }
        }
        runCatching {
            cm.registerNetworkCallback(request, callback)
            networkCallback = callback
        }.onFailure { e ->
            Log.w(AppConfig.TAG, "Failed to register physical network callback: ${e.message}")
        }
    }

    private fun stopPhysicalNetworkObserver() {
        networkCheckJob?.cancel()
        networkCheckJob = null
        offlineRecoveryJob?.cancel()
        offlineRecoveryJob = null
        val cb = networkCallback ?: return
        networkCallback = null
        val ctx = appContext ?: return
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return
        runCatching { cm.unregisterNetworkCallback(cb) }
    }

    suspend fun refreshPhysicalNetworkState(context: Context, force: Boolean = false) {
        if (!V2RayServiceManager.isRunning() ||
            !MmkvManager.decodeSettingsBool(AppConfig.PREF_NETWORK_CHECK_ENABLED, true)
        ) {
            updatePhysicalOfflineState(false)
            return
        }
        val now = System.currentTimeMillis()
        if (!force && now - lastRefreshTimeMs < 2_000L) return
        lastRefreshTimeMs = now
        val state = arbitratePhysicalNetwork(context)
        updatePhysicalOfflineState(state == PhysicalNetworkState.NO_INTERNET)
    }

    /**
     * Запускает фоновый мониторинг доступности сервера.
     */
    fun startFailoverMonitor(service: Service) {
        stopFailoverMonitor()
        activeService = service
        appContext = service.applicationContext
        updatePhysicalOfflineState(false)
        startPhysicalNetworkObserver(service.applicationContext)

        isMonitoring = true
        isProbing.set(false)

        if (!MmkvManager.decodeSettingsBool(AppConfig.PREF_AUTO_FAILOVER, true)) {
            Log.d(AppConfig.TAG, "Automatic failover disabled; passive server-pool scanning remains active")
            startStandbyPoolScanner(service)
            return
        }

        val thresholdKbps = MmkvManager.decodeSettingsString(AppConfig.PREF_SMART_FAILOVER_THRESHOLD_KBPS, "3")?.toDoubleOrNull() ?: 3.0
        val stallSec = MmkvManager.decodeSettingsString(AppConfig.PREF_SMART_FAILOVER_STALL_SEC, "3")?.toIntOrNull() ?: 3
        stallDetector = com.kiktor.v2whitelist.core.domain.failover.TrafficStallDetector(
            minUplinkBytes = 1500.0,
            thresholdDownBytes = thresholdKbps * 1024.0,
            requiredStallSeconds = stallSec
        )

        monitorJob = scope.launch {
            Log.i(AppConfig.TAG, "Failover monitor started. Waiting 10s warmup...")
            delay(10_000L) // Начальный прогрев туннеля
            while (isActive && isMonitoring && V2RayServiceManager.isRunning()) {
                val intervalSec = MmkvManager.decodeSettingsString(AppConfig.PREF_AUTO_FAILOVER_INTERVAL_SEC, "30")?.toLongOrNull() ?: 30L
                val checkIntervalMs = (intervalSec.coerceAtLeast(5L)) * 1000L

                delay(checkIntervalMs)
                if (!isActive || !isMonitoring || !V2RayServiceManager.isRunning()) break

                // Периодический Heartbeat
                runHeartbeatCheck(service)
            }
        }

        // Warm a small Xray standby pool while the current Xray tunnel is healthy.
        // Android has one VPN TUN only; native AWG candidates are excluded here.
        startStandbyPoolScanner(service)
    }

    /**
     * Gradually verifies Xray profiles in the background and warms the VIP cache.
     * The app process is bypassed from its own Xray VPN, so checks use the physical
     * network without creating another VPN/TUN. AWG is never scanned here.
     */
    private fun startStandbyPoolScanner(service: Service) {
        standbyScanJob?.cancel()
        standbyScanJob = scope.launch {
            delay(15_000L)
            var cursor = 0
            while (isActive && isMonitoring && V2RayServiceManager.isRunning()) {
                val busy = SmartConnectManager.isScanning.get() ||
                    FullScanManager.state.value.isScanning ||
                    AndroidMultiTunnelManager.isActive()
                if (busy) { delay(8_000L); continue }

                val currentGuid = MmkvManager.getSelectServer()
                val vip = MmkvManager.getVipCache().toSet()
                // Recheck VIP entries too. Otherwise a server that failed after the
                // initial full scan remains in Top forever and can never recover.
                // Xray candidates are tested without replacing the active tunnel;
                // AWG candidates need exclusive ownership of Android's single TUN.
                val candidates = SmartConnectManager.filterServers(
                    MmkvManager.decodeServerList(), excludeGuid = currentGuid
                ).filter { (_, profile) -> !profile.isAmneziaWg }
                if (candidates.isEmpty()) { delay(60_000L); continue }
                if (cursor >= candidates.size) cursor = 0
                val batchSize = minOf(12, candidates.size)
                val batch = (0 until batchSize).map { offset -> candidates[(cursor + offset) % candidates.size] }
                cursor = (cursor + batchSize) % candidates.size

                val results = withTimeoutOrNull(12_000L) {
                    NodeTesterManager.testServers(
                        context = service.applicationContext,
                        servers = batch,
                        totalTimeoutMs = 8_000L,
                        perServerTimeoutMs = 2_200L,
                        tcpPrecheckTimeoutMs = 1_000,
                        retryOnTcpTimeout = false,
                        maxInconclusiveTimeouts = 4,
                        stopAfterFastServer = false
                    )
                }.orEmpty()
                val measured = results
                    .filter { it.third > 0L && it.third < Long.MAX_VALUE }
                    .associateBy { it.first }

                for ((guid, profile) in batch) {
                    if (!isActive || !isMonitoring || !V2RayServiceManager.isRunning()) break
                    if (SmartConnectManager.isScanning.get() || FullScanManager.state.value.isScanning ||
                        AndroidMultiTunnelManager.isActive()) break

                    val candidate = measured[guid]
                    val verified = if (candidate != null) {
                        if (MmkvManager.decodeSettingsBool(AppConfig.PREF_PROFILE_CHECK_ENABLED, true)) {
                            NodeTesterManager.verifyProfile(
                                context = service.applicationContext,
                                guid = guid,
                                showStatus = false,
                                customTimeoutMs = 2_500,
                                preMeasuredLatencyMs = candidate.third
                            )
                        } else {
                            MmkvManager.encodeServerTestDelayMillis(guid, candidate.third)
                            true
                        }
                    } else {
                        false
                    }

                    if (verified && candidate != null) {
                        standbyFailureCounts.remove(guid)
                        MmkvManager.addVipServer(guid)
                        GeekModeLogger.log("Failover", "Standby pool verified: ${profile.remarks} (${candidate.third}ms)")
                    } else if (guid in vip) {
                        val misses = (standbyFailureCounts[guid] ?: 0) + 1
                        if (misses >= 2) {
                            standbyFailureCounts.remove(guid)
                            MmkvManager.removeVipServer(guid)
                            GeekModeLogger.log("Failover", "Removed stale Top entry after $misses failed background checks: ${profile.remarks}")
                        } else {
                            standbyFailureCounts[guid] = misses
                        }
                    }
                }
                delay(if (cursor == 0) 60_000L else 8_000L)
            }
        }
    }

    /**
     * Останавливает фоновый мониторинг.
     */
    fun stopFailoverMonitor() {
        isMonitoring = false
        activeService = null
        monitorJob?.cancel()
        monitorJob = null
        standbyScanJob?.cancel()
        standbyScanJob = null
        killswitchRecoveryJob?.cancel()
        killswitchRecoveryJob = null
        stallDetector?.reset()
        isProbing.set(false)
        stopPhysicalNetworkObserver()
        updatePhysicalOfflineState(false)
        Log.d(AppConfig.TAG, "Failover monitor stopped")
    }

    /**
     * Запускает быструю проверку туннеля (или восстановление Killswitch) при пробуждении экрана,
     * выходе из Doze или смене/восстановлении физической сети.
     */
    fun triggerWakeupCheck(service: Service?, source: String) {
        val svc = service ?: activeService ?: return
        val killswitchHold = V2RayServiceManager.isKillswitchHoldActive()
        if (!MmkvManager.decodeSettingsBool(AppConfig.PREF_AUTO_FAILOVER, true) && !killswitchHold) {
            return
        }
        val now = android.os.SystemClock.elapsedRealtime()
        if (now - lastWakeupCheckMs < 5_000L) return
        lastWakeupCheckMs = now

        if (killswitchHold) {
            GeekModeLogger.log("Failover", "Wakeup ($source): Killswitch hold active, attempting recovery")
            scope.launch { attemptKillswitchRecovery(svc) }
            return
        }

        if (isMonitoring && V2RayServiceManager.isRunning() && !isProbing.get() && !isSwitching.get()) {
            scope.launch {
                delay(800L)
                if (isMonitoring && V2RayServiceManager.isRunning() && !isProbing.get() && !isSwitching.get()) {
                    triggerExpressProbe(svc, "Wakeup ($source)")
                }
            }
        }
    }

    /**
     * Периодически проверяет физическую сеть и пытается переподключиться при активном Killswitch Hold.
     */
    fun startKillswitchRecoveryLoop(service: Service) {
        activeService = service
        appContext = service.applicationContext
        startPhysicalNetworkObserver(service.applicationContext)
        killswitchRecoveryJob?.cancel()
        killswitchRecoveryJob = scope.launch {
            while (isActive && V2RayServiceManager.isKillswitchHoldActive()) {
                delay(15_000L)
                if (!isActive || !V2RayServiceManager.isKillswitchHoldActive()) break
                attemptKillswitchRecovery(service)
            }
        }
    }

    private suspend fun attemptKillswitchRecovery(service: Service) {
        if (!V2RayServiceManager.isKillswitchHoldActive()) return
        if (!isSwitching.compareAndSet(false, true)) return
        try {
            val state = arbitratePhysicalNetwork(service)
            if (!com.kiktor.v2whitelist.core.domain.failover.FailoverServerSelector.shouldProceedWithFailover(state)) {
                updatePhysicalOfflineState(true)
                return
            }
            updatePhysicalOfflineState(false)
            val recoveryEsapCtx = AndroidEsapManager.resolveFromPhysicalState(state)
            GeekModeLogger.log("Failover", "Killswitch recovery: physical network available ($state, esap=$recoveryEsapCtx), searching for server...")
            SmartConnectManager.switchServer(service.applicationContext, networkContext = recoveryEsapCtx)
        } finally {
            isSwitching.set(false)
        }
    }

    /**
     * Принимает сэмпл скорости трафика от коллектора (вызывается раз в секунду).
     * Используется для мгновенной детекции затыков:
     * если есть исходящий трафик но входящий упал — туннель заглушен.
     */
    fun onTrafficSample(service: Service?, proxyUpRate: Double, proxyDownRate: Double) {
        if (!isMonitoring || service == null || !V2RayServiceManager.isRunning()) return
        val smartEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_SMART_FAILOVER_ENABLED, true)
        if (!smartEnabled) return
        if (isProbing.get()) return

        if (stallDetector?.onTrafficSample(proxyUpRate, proxyDownRate) == true) {
            triggerExpressProbe(
                service,
                "Traffic stall detected: Up ${"%.1f".format(proxyUpRate / 1024)} KB/s >= 1.5 KB/s but Down ${"%.1f".format(proxyDownRate / 1024)} KB/s"
            )
        }
    }

    /**
     * Выполняет экспресс-проверку текущего туннеля при подозрении на затык.
     */
    private fun triggerExpressProbe(service: Service, reason: String) {
        scope.launch {
            if (!isProbing.compareAndSet(false, true)) return@launch
            try {
                GeekModeLogger.log("Failover", "Triggering express probe. Reason: $reason")
                val delayMs = testTunnelDelay(service, 4000L)
                if (delayMs <= 0L || delayMs > 5000L) {
                    GeekModeLogger.log("Failover", "Express probe failed ($delayMs ms). Retrying in 1.5s...")
                    delay(1500L)
                    if (!V2RayServiceManager.isRunning()) return@launch
                    val retryDelay = testTunnelDelay(service, 4500L)
                    if (retryDelay <= 0L || retryDelay > 5500L) {
                        GeekModeLogger.log("Failover", "Express probe retry confirmed tunnel dead ($retryDelay ms). Initiating failover...")
                        handleServerFailure(service, reason)
                    } else {
                        stallDetector?.reset()
                        updatePhysicalOfflineState(false)
                        GeekModeLogger.log("Failover", "Express probe retry passed ($retryDelay ms). Tunnel is alive, false alarm.")
                    }
                } else {
                    stallDetector?.reset()
                    updatePhysicalOfflineState(false)
                    GeekModeLogger.log("Failover", "Express probe passed ($delayMs ms). Tunnel is alive, false alarm.")
                }
            } finally {
                isProbing.set(false)
            }
        }
    }

    /**
     * Выполняет плановую проверку туннеля (Heartbeat).
     */
    private suspend fun runHeartbeatCheck(service: Service) {
        if (!isProbing.compareAndSet(false, true)) return
        try {
            val delayMs = testTunnelDelay(service, 5000L)
            if (delayMs <= 0L || delayMs > 6000L) {
                GeekModeLogger.log("Failover", "Heartbeat probe failed ($delayMs ms). Retrying in 2.0s...")
                delay(2000L)
                val retryDelay = testTunnelDelay(service, 5000L)
                if (retryDelay <= 0L || retryDelay > 6000L) {
                    GeekModeLogger.log("Failover", "Heartbeat retry failed ($retryDelay ms). Initiating failover...")
                    handleServerFailure(service, "Heartbeat check failed twice")
                } else {
                    updatePhysicalOfflineState(false)
                    GeekModeLogger.log("Failover", "Heartbeat retry succeeded ($retryDelay ms)")
                }
            } else {
                updatePhysicalOfflineState(false)
            }
        } finally {
            isProbing.set(false)
        }
    }

    /**
     * Тестирует задержку через активный туннель: сначала через прерываемый локальный SOCKS5
     * (чтобы не зависать на 12с блокирующем JNI measureDelay), и через coreController только когда SOCKS5 недоступен.
     */
    private suspend fun testTunnelDelay(context: Context, timeoutMs: Long): Long = withContext(Dispatchers.IO) {
        try {
            withTimeoutOrNull(timeoutMs) {
                // AWG does not run the Xray core or expose its local SOCKS port.
                // Probe real target services through the active Android VPN network instead.
                if (V2RayServiceManager.isAmneziaWgActive()) {
                    val result = AmneziaWgRuntime.probeConnectivity(context.applicationContext)
                    if (!result.internetReachable) return@withTimeoutOrNull -1L
                    val samples = listOf(result.youtubeLatencyMs, result.telegramLatencyMs).filter { it > 0L }
                    return@withTimeoutOrNull samples.maxOrNull() ?: -1L
                }

                val socksPort = SettingsManager.getSocksPort()
                val canUseLocalSocks = socksPort > 0 &&
                    (!SettingsManager.isHideTunnelEnabled() || SettingsManager.isUsingHevTun())
                if (canUseLocalSocks) {
                    val targetProbe = SpeedtestManager.testTargetServicesThroughProxy(
                        socksPort = socksPort,
                        timeoutMs = timeoutMs.toInt()
                    )
                    if (targetProbe.allReachable) return@withTimeoutOrNull targetProbe.latencyMs
                    return@withTimeoutOrNull -1L
                }
                val delayUrl = SettingsManager.getDelayTestUrl()
                val res = V2RayServiceManager.measureDelay(delayUrl)
                if (res > 0) return@withTimeoutOrNull res
                -1L
            } ?: -1L
        } catch (_: Exception) {
            -1L
        }
    }

    /**
     * Обрабатывает подтверждённый сбой сервера.
     * Проводит арбитраж физической сети и переключает сервер если интернет есть.
     */
    private suspend fun handleServerFailure(service: Service, reason: String) {
        if (!isSwitching.compareAndSet(false, true)) {
            GeekModeLogger.log("Failover", "handleServerFailure: already switching, skipping ($reason)")
            return
        }
        try {
            val physicalState = arbitratePhysicalNetwork(service)
            GeekModeLogger.log("Failover", "Physical network arbitration result: $physicalState (Trigger: $reason)")

            if (!com.kiktor.v2whitelist.core.domain.failover.FailoverServerSelector.shouldProceedWithFailover(physicalState)) {
                updatePhysicalOfflineState(true)
                GeekModeLogger.log("Failover", "Physical network is down. Aborting failover, staying on current node.")
                return
            }
            updatePhysicalOfflineState(false)

            val personalCfg = PersonalServersManager.getConfig()
            if (personalCfg.enabled) {
                val currentGuid = MmkvManager.getSelectServer()
                val currentProfile = currentGuid?.let { MmkvManager.decodeServerConfig(it) }
                val isCurrentPersonal = currentProfile != null && com.kiktor.v2whitelist.core.model.PersonalServersConfig.isPersonalServer(currentProfile.subscriptionId)

                if (isCurrentPersonal && currentGuid != null) {
                    if (!personalCfg.selectedServerGuid.isNullOrBlank() && !personalCfg.fallbackToPublicOnFailure) {
                        GeekModeLogger.log("Failover", "Personal server statically selected and fallback to public is disabled. Aborting failover, staying on personal node.")
                        return
                    }
                    // Дополнительная проверка перед уходом с доверенного сервера (защита от ложных срабатываний)
                    val recheckDelay = testTunnelDelay(service, 5000L)
                    if (recheckDelay > 0L) {
                        stallDetector?.reset()
                        GeekModeLogger.log("Failover", "Personal server ${currentProfile?.remarks} responded on recheck (${recheckDelay}ms). Staying on personal node.")
                        return
                    }
                }
            }

            val failingGuid = MmkvManager.getSelectServer()
            AndroidEsapManager.onSessionEnded(service.applicationContext, endedByFailure = true)
            val failoverEsapCtx = AndroidEsapManager.resolveFromPhysicalState(physicalState)

            if (AndroidMultiTunnelManager.isActive()) {
                val instantSlot = AndroidMultiTunnelManager.tryInstantFailover(reason)
                if (instantSlot != null) {
                    V2RayServiceManager.updateActiveServerForMultiTunnel(
                        instantSlot.serverGuid,
                        networkContext = failoverEsapCtx
                    )
                    stallDetector?.reset()
                    GeekModeLogger.log(
                        "MultiTunnel",
                        "Instant failover succeeded -> ${instantSlot.chainTag} (${instantSlot.serverRemarks}) without Xray/TUN restart [esap=$failoverEsapCtx]"
                    )
                    return
                }
            }

            if (!failingGuid.isNullOrBlank()) {
                SmartConnectManager.markServerFailed(failingGuid)
            }

            GeekModeLogger.log("Failover", "Triggering SmartConnectManager.switchServer due to: $reason [esap=$failoverEsapCtx]")
            NotificationManager.showFailoverNotification()
            val switched = SmartConnectManager.switchServer(
                service.applicationContext,
                networkContext = failoverEsapCtx,
                isFailover = true
            )
            if (!switched) {
                val killswitchOn = SettingsManager.isVpnMode() &&
                    MmkvManager.decodeSettingsBool(AppConfig.PREF_VPN_KILLSWITCH, false)
                if (killswitchOn) {
                    GeekModeLogger.log("Failover", "switchServer failed and Killswitch is enabled — holding empty TUN")
                    V2RayServiceManager.enterKillswitchHold(service)
                } else {
                    GeekModeLogger.log("Failover", "switchServer failed, keeping failover monitor active for next retry")
                }
            }
        } finally {
            isSwitching.set(false)
        }
    }

    /**
     * Выбор следующего сервера:
     * 1. Приоритет VIP Cache (быстрый путь)
     * 2. Следующий по порядку в основном списке
     */
    fun selectNextServer(currentGuid: String?): String? {
        val allServers = MmkvManager.decodeServerList()
        if (allServers.size <= 1) return null

        val filteredPairs = SmartConnectManager.filterServers(allServers, excludeGuid = currentGuid)
        if (filteredPairs.isEmpty()) return null

        val vipGuids = MmkvManager.getVipCache()
        val next = com.kiktor.v2whitelist.core.domain.failover.FailoverServerSelector.selectNextServer(
            currentGuid = currentGuid,
            candidates = filteredPairs,
            vipGuids = vipGuids
        )
        return next?.first
    }

    /**
     * Физический арбитраж сети в обход VPN.
     * Проверяет ya.ru и google.com через реальные сетевые адаптеры устройства.
     */
    suspend fun arbitratePhysicalNetwork(context: Context): PhysicalNetworkState {
        val checkEnabled = MmkvManager.decodeSettingsBool(AppConfig.PREF_NETWORK_CHECK_ENABLED, true)
        if (!checkEnabled) return PhysicalNetworkState.FULL_INTERNET // assume full internet if check is disabled

        val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return PhysicalNetworkState.NO_INTERNET

        val active = cm.activeNetwork
        val activeCaps = active?.let { cm.getNetworkCapabilities(it) }
        var physicalNet: android.net.Network? = if (
            active != null &&
            activeCaps != null &&
            activeCaps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) &&
            !activeCaps.hasTransport(NetworkCapabilities.TRANSPORT_VPN) &&
            activeCaps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
        ) {
            active
        } else {
            null
        }

        if (physicalNet == null) {
            var bestScore = -1
            for (net in cm.allNetworks) {
                val caps = cm.getNetworkCapabilities(net) ?: continue
                if (!caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) ||
                    caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
                ) {
                    continue
                }
                val validated = caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
                val notSuspended = android.os.Build.VERSION.SDK_INT < android.os.Build.VERSION_CODES.P ||
                    caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_SUSPENDED)
                val score = when {
                    validated && notSuspended -> 3
                    notSuspended -> 2
                    else -> 1
                }
                if (score > bestScore) {
                    bestScore = score
                    physicalNet = net
                    if (score == 3) break
                }
            }
        }

        if (physicalNet == null) return PhysicalNetworkState.NO_INTERNET

        var yaOk = false
        var youtubeOk = false
        var telegramWebOk = false
        var telegramShortOk = false
        val net = physicalNet

        val domesticUrl = MmkvManager.decodeSettingsString(AppConfig.PREF_NETWORK_CHECK_URL_2, "ya.ru")
            ?.takeIf { it.isNotBlank() } ?: "ya.ru"
        val normalizedDomesticUrl = if (
            domesticUrl.startsWith("http://", true) || domesticUrl.startsWith("https://", true)
        ) domesticUrl else "https://$domesticUrl"

        // Probe the services this client is expected to restore, not Google as a proxy
        // for "foreign internet". Google can be blocked independently of YouTube/Telegram.
        // All three requests use the selected physical Network, bypassing the VPN tunnel.
        kotlinx.coroutines.withContext(Dispatchers.IO) {
            val domesticDef = async { checkDirectUrl(net, normalizedDomesticUrl, "GET", 1800) }
            val youtubeDef = async {
                checkDirectUrl(net, "https://www.youtube.com/generate_204", "GET", 1800)
            }
            val telegramWebDef = async { checkDirectUrl(net, "https://web.telegram.org/", "GET", 1800) }
            val telegramShortDef = async { checkDirectUrl(net, "https://t.me/", "GET", 1800) }
            yaOk = domesticDef.await()
            youtubeOk = youtubeDef.await()
            telegramWebOk = telegramWebDef.await()
            telegramShortOk = telegramShortDef.await()

            // If ordinary Yandex HTTPS fails because of Private DNS/DoT restrictions,
            // retain the existing direct-DNS/IP fallback for whitelist detection.
            if (!yaOk) {
                yaOk = WhitelistDnsFallbackHelper.checkPhysicalNetworkWhitelistFallback(
                    context, net, normalizedDomesticUrl, 1800
                )
                if (yaOk) {
                    GeekModeLogger.log(
                        "Failover",
                        "Physical network: $normalizedDomesticUrl accessible via Whitelist DNS/IP fallback"
                    )
                }
            }
        }

        val telegramOk = telegramWebOk || telegramShortOk
        val state = classifyPhysicalNetworkAccess(
            youtubeReachable = youtubeOk,
            telegramReachable = telegramOk,
            domesticReachable = yaOk
        )
        GeekModeLogger.log(
            "Failover",
            "Physical network target probe: YouTube=$youtubeOk Telegram=$telegramOk " +
                "(web=$telegramWebOk, t.me=$telegramShortOk) domestic=$yaOk -> $state"
        )
        return state
    }

    /**
     * Classifies the physical network against the services this client is meant to restore.
     * A single reachable target is enough to attempt a full server scan; both targets are
     * needed only for the separate "direct access is already sufficient" decision.
     */
    internal fun classifyPhysicalNetworkAccess(
        youtubeReachable: Boolean,
        telegramReachable: Boolean,
        domesticReachable: Boolean
    ): PhysicalNetworkState = when {
        youtubeReachable || telegramReachable -> PhysicalNetworkState.FULL_INTERNET
        domesticReachable -> PhysicalNetworkState.WHITELIST_ONLY
        else -> PhysicalNetworkState.NO_INTERNET
    }

    private fun checkDirectUrl(network: android.net.Network, urlStr: String, method: String, timeoutMs: Int): Boolean {
        var conn: HttpURLConnection? = null
        return try {
            val url = URL(urlStr)
            conn = network.openConnection(url) as HttpURLConnection
            conn.requestMethod = method
            conn.connectTimeout = timeoutMs
            conn.readTimeout = timeoutMs
            conn.instanceFollowRedirects = false
            val code = conn.responseCode
            code in 200..399
        } catch (_: Exception) {
            false
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }
}
