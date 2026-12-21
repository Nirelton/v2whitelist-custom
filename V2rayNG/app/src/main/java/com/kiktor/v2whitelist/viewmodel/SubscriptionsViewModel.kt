package com.kiktor.v2whitelist.viewmodel

import androidx.lifecycle.ViewModel
import com.kiktor.v2whitelist.dto.SubscriptionCache
import com.kiktor.v2whitelist.dto.SubscriptionItem
import com.kiktor.v2whitelist.handler.MmkvManager
import com.kiktor.v2whitelist.handler.SettingsChangeManager
import com.kiktor.v2whitelist.handler.SettingsManager

class SubscriptionsViewModel : ViewModel() {
    private val subscriptions: MutableList<SubscriptionCache> =
        MmkvManager.decodeSubscriptions().toMutableList()

    fun getAll(): List<SubscriptionCache> = subscriptions.toList()

    fun reload() {
        subscriptions.clear()
        subscriptions.addAll(MmkvManager.decodeSubscriptions())
    }

    fun remove(subId: String): Boolean {
        val changed = subscriptions.removeAll { it.guid == subId }
        if (changed) {
            if (subId == com.kiktor.v2whitelist.handler.WarpManager.WARP_SUB_ID) {
                // Keep the WARP profile pointer and its subscription row in sync.
                com.kiktor.v2whitelist.handler.WarpManager.clearWarpProfile()
            } else {
                MmkvManager.removeSubscription(subId)
            }
            SettingsChangeManager.makeSetupGroupTab()
        }
        return changed
    }

    fun update(subId: String, item: SubscriptionItem) {
        val idx = subscriptions.indexOfFirst { it.guid == subId }
        if (idx >= 0) {
            subscriptions[idx] = SubscriptionCache(subId, item)
            MmkvManager.encodeSubscription(subId, item)

            // Local AWG/WireGuard profiles have no remote URL. Mirror the normal
            // subscription enable/disable behavior without losing the imported file.
            if (subId.startsWith("local_awg_") || subId == com.kiktor.v2whitelist.handler.WarpManager.WARP_SUB_ID) {
                if (item.enabled) {
                    // If the profile was retained because it was the active tunnel
                    // during disable, restore that same GUID instead of importing a
                    // second copy from the raw backup.
                    val restoredStoredProfile = MmkvManager.restoreServerViaSubid(subId)
                    val alreadyPresent = restoredStoredProfile || MmkvManager.decodeServerList().any { guid ->
                        MmkvManager.decodeServerConfig(guid)?.subscriptionId == subId
                    }
                    if (!alreadyPresent) {
                        val raw = MmkvManager.decodeServerRaw(subId)
                        if (!raw.isNullOrBlank()) {
                            val profile = com.kiktor.v2whitelist.fmt.WireguardFmt.parseWireguardConfFile(raw)
                            if (profile != null) {
                                profile.subscriptionId = subId
                                profile.remarks = item.remarks
                                profile.description = com.kiktor.v2whitelist.handler.AngConfigManager.generateDescription(profile)
                                val guid = MmkvManager.encodeServerConfig("", profile)
                                MmkvManager.encodeServerRaw(guid, raw)
                            }
                        }
                    }
                    // Keep the displayed server name in sync when the subscription is renamed.
                    MmkvManager.decodeServerList().forEach { guid ->
                        val profile = MmkvManager.decodeServerConfig(guid) ?: return@forEach
                        if (profile.subscriptionId == subId && profile.remarks != item.remarks) {
                            profile.remarks = item.remarks
                            profile.description = com.kiktor.v2whitelist.handler.AngConfigManager.generateDescription(profile)
                            MmkvManager.encodeServerConfig(guid, profile)
                        }
                    }
                } else {
                    MmkvManager.removeServerViaSubid(subId)
                }
                SettingsChangeManager.makeSetupGroupTab()
            }
        }
    }

    fun swap(fromPosition: Int, toPosition: Int) {
        if (fromPosition in subscriptions.indices && toPosition in subscriptions.indices) {
            val item = subscriptions.removeAt(fromPosition)
            subscriptions.add(toPosition, item)
            SettingsManager.swapSubscriptions(fromPosition, toPosition)
            SettingsChangeManager.makeSetupGroupTab()
        }
    }
}

