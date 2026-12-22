package com.kiktor.v2whitelist.service

import android.annotation.SuppressLint
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.R
import com.kiktor.v2whitelist.core.model.PersonalServersConfig
import com.kiktor.v2whitelist.handler.MmkvManager
import com.kiktor.v2whitelist.handler.NetworkManager
import com.kiktor.v2whitelist.handler.SettingsManager
import com.kiktor.v2whitelist.handler.SmartConnectManager
import com.kiktor.v2whitelist.handler.SubscriptionHelper
import com.kiktor.v2whitelist.handler.V2RayServiceManager
import java.util.concurrent.TimeUnit

/**
 * WorkManager задание для автообновления подписки раз в час.
 * Запускается в фоне даже когда приложение закрыто.
 * Показывает беззвучное уведомление пока обновляется.
 */
class SubscriptionUpdaterWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    private val notifManager = NotificationManagerCompat.from(applicationContext)
    private val notifId = 42

    @SuppressLint("MissingPermission")
    override suspend fun doWork(): Result {
        // WorkManager may start while Application is still migrating the stored subscription
        // records. Wait briefly so a valid subscription is not mistaken for an empty list.
        val startupReady = kotlinx.coroutines.withTimeoutOrNull(30_000L) {
            SubscriptionHelper.awaitStartupInitialization()
            true
        } == true
        if (!startupReady) {
            Log.w(AppConfig.TAG, "SubscriptionUpdaterWorker: startup initialization timed out; deferring to next schedule")
            return Result.success()
        }

        val isManual = inputData.getBoolean(KEY_IS_MANUAL, false)
        if (!isManual && !MmkvManager.decodeSettingsBool(AppConfig.SUBSCRIPTION_AUTO_UPDATE, true)) {
            Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: skipped (auto-update disabled in settings)")
            return Result.success()
        }

        val hasCustomSubs = SubscriptionHelper.loadCustomSubs().any { it.enabled && !it.id.startsWith("local_awg_") }
        val hasRegularSubs = MmkvManager.decodeSubscriptions().any {
            !it.guid.startsWith("custom_sub_") &&
                !it.guid.startsWith("local_awg_") &&
                it.guid != com.kiktor.v2whitelist.handler.WarpManager.WARP_SUB_ID &&
                it.subscription.url.isNotBlank() &&
                !PersonalServersConfig.isPersonalServer(it.guid) &&
                it.subscription.enabled
        }
        if (!hasCustomSubs && !hasRegularSubs) {
            Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: skipped (no enabled non-personal subscriptions)")
            return Result.success()
        }

        if (SmartConnectManager.isScanning.get()) {
            // Do not silently lose a scheduled refresh just because Smart Connect is
            // busy. Wait briefly for its current transaction to finish, then update.
            val scanFinished = kotlinx.coroutines.withTimeoutOrNull(90_000L) {
                while (SmartConnectManager.isScanning.get()) kotlinx.coroutines.delay(1_000L)
                true
            } == true
            if (!scanFinished) {
                Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: scan remained busy; deferring this refresh")
                return Result.success()
            }
        }

        val onlyViaVpn = MmkvManager.decodeSettingsBool(AppConfig.PREF_UPDATE_SUB_ONLY_VIA_VPN, false)
        if (onlyViaVpn) {
            val isVpnActive = NetworkManager.isVpnActive(applicationContext)
            val socksPort = SettingsManager.getSocksPort()
            val hasActiveProxy = socksPort > 0 && SmartConnectManager.isProxyRunning(socksPort)
            val hasSystemVpn = NetworkManager.isSystemVpnTransport(applicationContext)
            val isVpnRunning = V2RayServiceManager.isRunning()
            if (!isVpnActive || (!hasActiveProxy && !hasSystemVpn && !isVpnRunning)) {
                Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: skipped (only-via-VPN enabled, no active VPN)")
                return Result.success()
            }
        }

        Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: starting background subscription update (sequential mode)")
        showNotification()
        return try {
            // sequential=true: перебираем зеркала по одному, без параллельных GlobalScope-корутин.
            // Ограничиваем таймаутом 2 минуты, чтобы воркер не зависал в фоне бесконечно
            // updateSubscription intentionally keeps a Unit API for existing callers.
            // Compare per-subscription timestamps so this worker does not report a successful
            // refresh when every mirror failed, the update mutex was busy, or no usable body
            // was parsed. A successful HTTP response alone is not proof of an applied update.
            val beforeUpdates = MmkvManager.decodeSubscriptions()
                .associate { it.guid to it.subscription.lastUpdated }
            val completed = kotlinx.coroutines.withTimeoutOrNull(120_000L) {
                SubscriptionHelper.updateSubscription(
                    applicationContext,
                    sequential = true,
                    silent = true,
                    forceYandexOnWhitelist = true
                )
                true
            }
            if (completed == true) {
                val changedSubscriptions = MmkvManager.decodeSubscriptions().count { cache ->
                    cache.subscription.lastUpdated > (beforeUpdates[cache.guid] ?: 0L)
                }
                if (changedSubscriptions > 0) {
                    Log.i(
                        AppConfig.TAG,
                        "SubscriptionUpdaterWorker: applied updates for $changedSubscriptions subscription(s)"
                    )
                } else {
                    Log.w(
                        AppConfig.TAG,
                        "SubscriptionUpdaterWorker: run finished but no subscription timestamp advanced; " +
                            "all routes may have failed, returned invalid data, or update was already in progress"
                    )
                }
            } else {
                Log.w(AppConfig.TAG, "SubscriptionUpdaterWorker: update timed out after 120s")
            }
            Result.success()
        } catch (e: Exception) {
            // ВАЖНО: используем success() а не retry()!
            // У PeriodicWork retry накапливается и после N попыток WorkManager переводит задачу
            // в состояние FAILED — и она больше никогда не запустится.
            // Для фонового обновления подписки ошибка не критична: попробуем в следующий раз.
            Log.e(AppConfig.TAG, "SubscriptionUpdaterWorker: update failed, will retry on next schedule", e)
            Result.success()
        } finally {
            cancelNotification()
        }
    }

    private fun cancelNotification() {
        try {
            notifManager.cancel(notifId)
            val nm = applicationContext.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager
            nm?.cancel(notifId)
        } catch (e: Exception) {
            Log.e(AppConfig.TAG, "Failed to cancel notification", e)
        }
    }

    @SuppressLint("MissingPermission")
    private fun showNotification() {
        // Создаём тихий канал (IMPORTANCE_MIN = без звука, без вибрации, без иконки в статус-баре)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                AppConfig.SUBSCRIPTION_UPDATE_CHANNEL,
                AppConfig.SUBSCRIPTION_UPDATE_CHANNEL_NAME,
                NotificationManager.IMPORTANCE_MIN
            ).apply {
                setShowBadge(false)
            }
            notifManager.createNotificationChannel(channel)
        }

        val notification = NotificationCompat.Builder(applicationContext, AppConfig.SUBSCRIPTION_UPDATE_CHANNEL)
            .setContentTitle(applicationContext.getString(R.string.status_updating_subscription))
            .setSmallIcon(R.drawable.ic_stat_name)
            .setPriority(NotificationCompat.PRIORITY_MIN)   // минимальный приоритет = беззвучное
            .setOngoing(false)                              // НЕ ongoing, чтобы уведомление легко снималось системой и смахивалось
            .setAutoCancel(true)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .setSilent(true)
            .build()

        try {
            notifManager.notify(notifId, notification)
        } catch (e: Exception) {
            Log.e(AppConfig.TAG, "Failed to show notification", e)
        }
    }

    companion object {
        private const val KEY_IS_MANUAL = "is_manual"

        /**
         * Регистрирует периодическое задание при старте приложения.
         * Использует KEEP: не трогает уже живую задачу, чтобы не сбивать таймер.
         * Если задача умерла (FAILED/CANCELLED) — WorkManager сам её пересоздаст.
         */
        fun schedule(context: Context) {
            val workManager = WorkManager.getInstance(context)

            val isEnabled = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsBool(AppConfig.SUBSCRIPTION_AUTO_UPDATE, true)
            if (!isEnabled) {
                workManager.cancelUniqueWork(AppConfig.SUBSCRIPTION_UPDATE_TASK_NAME)
                Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: cancelled (disabled in settings)")
                return
            }

            val request = buildRequest(context)

            // KEEP: если задача уже работает — не трогаем её (не сбиваем таймер!).
            // Задача пересоздаётся только при первом запуске или после смерти.
            workManager.enqueueUniquePeriodicWork(
                AppConfig.SUBSCRIPTION_UPDATE_TASK_NAME,
                ExistingPeriodicWorkPolicy.KEEP,
                request
            )
            Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: schedule() called (KEEP policy)")
        }

        /**
         * Принудительно пересоздаёт задачу с новыми параметрами.
         * Вызывать когда пользователь изменил настройки (интервал, вкл/выкл).
         */
        fun reschedule(context: Context) {
            val workManager = WorkManager.getInstance(context)

            val isEnabled = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsBool(AppConfig.SUBSCRIPTION_AUTO_UPDATE, true)
            if (!isEnabled) {
                workManager.cancelUniqueWork(AppConfig.SUBSCRIPTION_UPDATE_TASK_NAME)
                Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: cancelled (disabled in settings)")
                return
            }

            val request = buildRequest(context)

            // CANCEL_AND_REENQUEUE: применяем новые настройки немедленно.
            workManager.enqueueUniquePeriodicWork(
                AppConfig.SUBSCRIPTION_UPDATE_TASK_NAME,
                ExistingPeriodicWorkPolicy.CANCEL_AND_REENQUEUE,
                request
            )
            Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: rescheduled with new settings")
        }

        private fun buildRequest(context: Context): androidx.work.PeriodicWorkRequest {
            val intervalStr = com.kiktor.v2whitelist.handler.MmkvManager.decodeSettingsString(
                AppConfig.SUBSCRIPTION_AUTO_UPDATE_INTERVAL,
                AppConfig.SUBSCRIPTION_DEFAULT_UPDATE_INTERVAL
            )
            val intervalMinutes = intervalStr?.toLongOrNull() ?: 30L
            val finalInterval = if (intervalMinutes < 15) 15L else intervalMinutes

            val constraints = androidx.work.Constraints.Builder()
                .setRequiredNetworkType(androidx.work.NetworkType.CONNECTED)
                .build()

            return PeriodicWorkRequestBuilder<SubscriptionUpdaterWorker>(
                finalInterval, TimeUnit.MINUTES
            )
                .setConstraints(constraints)
                .build() // Убираем setBackoffCriteria — retry больше не используется
        }

        /**
         * Запускает обновление подписки немедленно (один раз).
         */
        fun runOnce(context: Context) {
            val request = androidx.work.OneTimeWorkRequestBuilder<SubscriptionUpdaterWorker>()
                .setInputData(workDataOf(KEY_IS_MANUAL to true))
                .build()
            WorkManager.getInstance(context).enqueue(request)
            Log.i(AppConfig.TAG, "SubscriptionUpdaterWorker: one-time update triggered manually")
        }
    }
}
