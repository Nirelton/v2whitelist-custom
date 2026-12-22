package com.kiktor.v2whitelist.ui

import android.content.Intent
import android.os.Bundle
import android.net.Uri
import android.provider.OpenableColumns
import android.view.LayoutInflater
import android.view.View
import android.widget.TextView
import android.widget.EditText
import android.widget.ImageView
import androidx.appcompat.app.AlertDialog
import androidx.activity.result.contract.ActivityResultContracts
import androidx.recyclerview.widget.ItemTouchHelper
import androidx.recyclerview.widget.LinearLayoutManager
import androidx.recyclerview.widget.RecyclerView
import com.kiktor.v2whitelist.helper.LegacySubBackupRecovery
import com.kiktor.v2whitelist.helper.SimpleItemTouchHelperCallback
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.R
import com.kiktor.v2whitelist.core.subscription.defaults.SubscriptionDeduplicator
import com.kiktor.v2whitelist.core.subscription.model.CustomSubData
import com.kiktor.v2whitelist.extension.toast
import com.kiktor.v2whitelist.handler.MmkvManager
import com.kiktor.v2whitelist.handler.SmartConnectManager
import com.kiktor.v2whitelist.util.JsonUtil
import com.kiktor.v2whitelist.util.MessageUtil
import com.kiktor.v2whitelist.util.Utils
import com.kiktor.v2whitelist.dto.SubscriptionItem
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.UUID

class CustomSubscriptionsActivity : BaseActivity() {

    private lateinit var tvEmpty: TextView
    private lateinit var rvSubscriptions: RecyclerView
    private lateinit var adapter: CustomSubscriptionAdapter

    private var customSubs = mutableListOf<CustomSubItem>()

    private val importAwgFiles = registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isNotEmpty()) importLocalAwgProfiles(uris)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentViewWithToolbar(R.layout.activity_custom_subscriptions, showHomeAsUp = true, title = getString(R.string.title_custom_subscriptions))

        tvEmpty = findViewById(R.id.tv_empty)
        rvSubscriptions = findViewById(R.id.rv_subscriptions)

        setupAddButton()
        setupImportButton()
        loadCustomSubs()
        setupRecyclerView()
    }

    private fun setupAddButton() {
        findViewById<View>(R.id.btn_add_sub).setOnClickListener {
            showAddDialog()
        }
    }

    private fun setupImportButton() {
        findViewById<View>(R.id.btn_import_awg_config).setOnClickListener {
            importAwgFiles.launch(arrayOf("*/*"))
        }
    }

    private fun importLocalAwgProfiles(uris: List<Uri>) {
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                var imported = 0
                var rejected = 0
                for (uri in uris) {
                    var importedGuid: String? = null
                    var localSubId: String? = null
                    try {
                        val normalized = contentResolver.openInputStream(uri)
                            ?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }
                            ?.removePrefix("\uFEFF")?.trim()
                            ?: throw IllegalStateException("Cannot read selected config")
                        val displayName = contentResolver.query(
                            uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null
                        )?.use { cursor ->
                            if (cursor.moveToFirst()) cursor.getString(0) else null
                        }?.substringBeforeLast('.')?.takeIf { it.isNotBlank() } ?: "WARP"

                        val profile = com.kiktor.v2whitelist.fmt.WireguardFmt.parseWireguardConfFile(normalized)
                            ?: throw IllegalArgumentException("Invalid WireGuard/AmneziaWG file")
                        val port = profile.serverPort?.toIntOrNull()
                        if (profile.secretKey.isNullOrBlank() ||
                            profile.publicKey.isNullOrBlank() ||
                            profile.server.isNullOrBlank() ||
                            port == null || port !in 1..65535 ||
                            profile.localAddress.isNullOrBlank()
                        ) {
                            throw IllegalArgumentException("Missing required WireGuard fields")
                        }

                        val newSubId = "local_awg_${UUID.randomUUID().toString().replace("-", "")}"
                        localSubId = newSubId
                        profile.remarks = displayName
                        profile.subscriptionId = newSubId
                        profile.description = com.kiktor.v2whitelist.handler.AngConfigManager.generateDescription(profile)
                        importedGuid = MmkvManager.encodeServerConfig("", profile)
                        MmkvManager.encodeServerRaw(importedGuid!!, normalized)
                        MmkvManager.encodeServerRaw(newSubId, normalized)

                        val subscription = SubscriptionItem().apply {
                            remarks = displayName
                            url = ""
                            enabled = true
                            autoUpdate = false
                        }
                        MmkvManager.encodeSubscription(newSubId, subscription)
                        imported++
                    } catch (_: Exception) {
                        importedGuid?.let { MmkvManager.removeServer(it) }
                        localSubId?.let { MmkvManager.removeSubscription(it) }
                        rejected++
                    }
                }
                imported to rejected
            }
            loadCustomSubs()
            adapter.notifyDataSetChanged()
            updateEmptyState()
            MessageUtil.sendMsg2UI(this@CustomSubscriptionsActivity, AppConfig.MSG_STATE_RELOAD_SERVER_LIST, "")
            val (imported, rejected) = result
            if (imported > 0) {
                loadCustomSubs()
                adapter.notifyDataSetChanged()
                updateEmptyState()
                toast(getString(R.string.local_awg_import_success, imported))
            }
            if (rejected > 0) toast(getString(R.string.local_awg_import_rejected, rejected))
        }
    }

    private fun showAddDialog(existingItem: CustomSubItem? = null) {
        val dialogView = LayoutInflater.from(this).inflate(R.layout.dialog_add_subscription, null)
        val etName = dialogView.findViewById<EditText>(R.id.et_sub_name)
        val etUrl = dialogView.findViewById<EditText>(R.id.et_sub_url)
        val etFilter = dialogView.findViewById<EditText>(R.id.et_sub_filter)
        val etGroupRegex = dialogView.findViewById<EditText>(R.id.et_sub_group_regex)
        val etSharePercent = dialogView.findViewById<EditText>(R.id.et_sub_share_percent)
        val cbWhitelist = dialogView.findViewById<com.google.android.material.checkbox.MaterialCheckBox>(R.id.cb_scenario_whitelist)
        val cbBlacklist = dialogView.findViewById<com.google.android.material.checkbox.MaterialCheckBox>(R.id.cb_scenario_blacklist)

        if (existingItem != null) {
            etName.setText(existingItem.name)
            etUrl.setText(existingItem.url)
            etFilter.setText(existingItem.filter)
            etGroupRegex.setText(existingItem.groupRegex)
            etSharePercent.setText(existingItem.sharePercent?.toString() ?: "")

            val rawScenarios = if (existingItem.targetScenarios.isNotEmpty()) {
                existingItem.targetScenarios
            } else {
                val defaultMatch = com.kiktor.v2whitelist.handler.DefaultSubscriptions.PREPOPULATED_SUBS.find { it.id == existingItem.id }
                defaultMatch?.targetScenarios ?: emptyList()
            }
            val scenarios = com.kiktor.v2whitelist.core.subscription.model.CustomSubData.normalizeScenarios(rawScenarios)
            cbWhitelist.isChecked = scenarios.contains(com.kiktor.v2whitelist.handler.SubscriptionHelper.SCENARIO_WHITELIST)
            cbBlacklist.isChecked = scenarios.contains(com.kiktor.v2whitelist.handler.SubscriptionHelper.SCENARIO_BLACKLIST)
        } else {
            // Для новых подписок по умолчанию отмечаем БС и ЧС
            cbWhitelist.isChecked = true
            cbBlacklist.isChecked = true
        }

        val builder = AlertDialog.Builder(this)
            .setTitle(R.string.custom_sub_add)
            .setView(dialogView)
            
        if (existingItem != null) {
            builder.setNeutralButton(R.string.btn_label_share) { _, _ ->
                val sharedSub = com.kiktor.v2whitelist.handler.DeepLinkManager.SharedSubscription(
                    name = existingItem.name,
                    url = existingItem.url,
                    filter = existingItem.filter,
                    groupRegex = existingItem.groupRegex,
                    targetScenarios = existingItem.targetScenarios
                )
                val base64 = com.kiktor.v2whitelist.handler.DeepLinkManager.encodeToDeepLinkData(sharedSub)
                val link = "${com.kiktor.v2whitelist.handler.DeepLinkManager.SCHEME_SUB}://?data=$base64"
                
                // Show QR and Link
                com.kiktor.v2whitelist.util.Utils.setClipboard(this, link)
                toast(R.string.toast_link_copied)
                
                // Optionally we could show a QR code dialog, but for now we copy to clipboard.
                val qrBitmap = com.kiktor.v2whitelist.util.QRCodeDecoder.createQRCode(link)
                if (qrBitmap != null) {
                    val iv = ImageView(this).apply {
                        setImageBitmap(qrBitmap)
                        setPadding(32, 32, 32, 32)
                    }
                    AlertDialog.Builder(this)
                        .setTitle(R.string.title_sub_qr_code)
                        .setView(iv)
                        .setPositiveButton(android.R.string.ok, null)
                        .show()
                }
            }
        }

        builder.setPositiveButton(android.R.string.ok) { _, _ ->
                val name = etName.text.toString().trim()
                val url = etUrl.text.toString().trim()
                val filter = etFilter.text.toString().trim()
                val groupRegex = etGroupRegex.text.toString().trim()
                val sharePercentStr = etSharePercent.text.toString().trim()
                val sharePercent = if (sharePercentStr.isNotEmpty()) sharePercentStr.toIntOrNull() else null

                val selectedScenarios = mutableListOf<String>()
                if (cbWhitelist.isChecked) selectedScenarios.add(com.kiktor.v2whitelist.handler.SubscriptionHelper.SCENARIO_WHITELIST)
                if (cbBlacklist.isChecked) selectedScenarios.add(com.kiktor.v2whitelist.handler.SubscriptionHelper.SCENARIO_BLACKLIST)

                if (name.isEmpty()) {
                    toast(R.string.sub_setting_remarks)
                    return@setPositiveButton
                }
                if (url.isEmpty() || !Utils.isValidUrl(url)) {
                    toast(R.string.toast_invalid_url)
                    return@setPositiveButton
                }

                if (existingItem != null) {
                    val newScenariosNorm = com.kiktor.v2whitelist.core.subscription.model.CustomSubData.normalizeScenarios(selectedScenarios)
                    val oldScenariosNorm = com.kiktor.v2whitelist.core.subscription.model.CustomSubData.normalizeScenarios(existingItem.targetScenarios)
                    val editedFieldsChanged = existingItem.name.trim() != name ||
                        existingItem.url.trim() != url ||
                        existingItem.filter.trim() != filter ||
                        existingItem.groupRegex.trim() != groupRegex ||
                        existingItem.sharePercent != sharePercent ||
                        oldScenariosNorm != newScenariosNorm

                    existingItem.name = name
                    existingItem.url = url
                    existingItem.filter = filter
                    existingItem.groupRegex = groupRegex
                    existingItem.sharePercent = sharePercent
                    existingItem.targetScenarios = selectedScenarios
                    existingItem.lastUpdateFailed = false
                    if (editedFieldsChanged && existingItem.id.startsWith("def_")) {
                        existingItem.userModified = true
                    }
                    val allSubs = MmkvManager.decodeSubscriptions()
                    allSubs.find { it.guid == "custom_sub_${existingItem.id}" }?.let {
                        it.subscription.remarks = name
                        it.subscription.url = url
                        it.subscription.filter = filter
                        it.subscription.sharePercent = sharePercent
                        it.subscription.lastUpdateFailed = false
                        MmkvManager.encodeSubscription(it.guid, it.subscription)
                    }
                    adapter.notifyDataSetChanged()
                } else {
                    val duplicate = customSubs.firstOrNull { SubscriptionDeduplicator.urlsOverlap(it.url, url) }
                    if (duplicate != null) {
                        showDuplicateSubDialog(
                            duplicate = duplicate,
                            name = name,
                            url = url,
                            filter = filter,
                            groupRegex = groupRegex,
                            sharePercent = sharePercent,
                            selectedScenarios = selectedScenarios
                        )
                        return@setPositiveButton
                    }
                    val sub = CustomSubItem(
                        id = System.currentTimeMillis().toString(),
                        name = name,
                        url = url,
                        filter = filter,
                        groupRegex = groupRegex,
                        enabled = true,
                        sharePercent = sharePercent,
                        targetScenarios = selectedScenarios
                    )
                    customSubs.add(sub)
                    adapter.notifyItemInserted(customSubs.size - 1)
                    toast(R.string.custom_sub_added)
                }

                saveCustomSubs()
                updateEmptyState()
            }
            .setNegativeButton(android.R.string.cancel, null)
            .show()
    }

    private fun showDuplicateSubDialog(
        duplicate: CustomSubItem,
        name: String,
        url: String,
        filter: String,
        groupRegex: String,
        sharePercent: Int?,
        selectedScenarios: List<String>
    ) {
        AlertDialog.Builder(this)
            .setTitle(R.string.custom_sub_duplicate_title)
            .setMessage(getString(R.string.custom_sub_duplicate_msg, duplicate.name))
            .setNegativeButton(android.R.string.cancel, null)
            .setPositiveButton(R.string.custom_sub_duplicate_merge) { _, _ ->
                val merged = SubscriptionDeduplicator.mergeIntoExisting(
                    existing = CustomSubData(
                        id = duplicate.id,
                        name = duplicate.name,
                        url = duplicate.url,
                        filter = duplicate.filter,
                        groupRegex = duplicate.groupRegex,
                        enabled = duplicate.enabled,
                        lastUpdated = duplicate.lastUpdated,
                        sharePercent = duplicate.sharePercent,
                        lastUpdateFailed = duplicate.lastUpdateFailed,
                        targetScenarios = duplicate.targetScenarios,
                        userModified = duplicate.userModified
                    ),
                    incomingName = name,
                    incomingUrl = url,
                    incomingFilter = filter,
                    incomingGroupRegex = groupRegex,
                    incomingSharePercent = sharePercent,
                    incomingScenarios = selectedScenarios
                )
                duplicate.name = merged.name
                duplicate.url = merged.url
                duplicate.filter = merged.filter
                duplicate.groupRegex = merged.groupRegex
                duplicate.sharePercent = merged.sharePercent
                duplicate.enabled = merged.enabled
                duplicate.lastUpdateFailed = merged.lastUpdateFailed
                duplicate.targetScenarios = merged.targetScenarios
                duplicate.userModified = merged.userModified

                val allSubs = MmkvManager.decodeSubscriptions()
                allSubs.find { it.guid == "custom_sub_${duplicate.id}" || it.guid == duplicate.id }?.let { cache ->
                    cache.subscription.remarks = duplicate.name
                    cache.subscription.url = duplicate.url
                    cache.subscription.filter = duplicate.filter
                    cache.subscription.sharePercent = duplicate.sharePercent
                    cache.subscription.enabled = true
                    cache.subscription.lastUpdateFailed = false
                    MmkvManager.encodeSubscription(cache.guid, cache.subscription)
                }

                val idx = customSubs.indexOf(duplicate)
                if (idx >= 0) adapter.notifyItemChanged(idx) else adapter.notifyDataSetChanged()
                saveCustomSubs()
                updateEmptyState()
                toast(R.string.custom_sub_merged)
            }
            .show()
    }

    private fun loadCustomSubs() {
        val json = MmkvManager.decodeSettingsString(AppConfig.PREF_CUSTOM_SUB_URLS)
        if (!json.isNullOrEmpty()) {
            try {
                val parsed = LegacySubBackupRecovery.parseCustomSubArray(json)
                customSubs.clear()
                customSubs.addAll(parsed.items.map { data ->
                    CustomSubItem(
                        id = data.id,
                        name = data.name,
                        url = data.url,
                        filter = data.filter,
                        groupRegex = data.groupRegex,
                        enabled = data.enabled,
                        lastUpdated = data.lastUpdated,
                        sharePercent = data.sharePercent,
                        lastUpdateFailed = data.lastUpdateFailed,
                        targetScenarios = data.targetScenarios,
                        userModified = data.userModified
                    )
                })
                var needsSave = parsed.modifiedOrSanitized

                // Обогащаем данными о последнем обновлении и сценариях
                val allSubs = MmkvManager.decodeSubscriptions()
                customSubs.forEach { sub ->
                    val realSub = allSubs.find { it.guid == "custom_sub_${sub.id}" || it.guid == sub.id }
                    if (!sub.enabled) {
                        if (sub.lastUpdated != 0L || sub.lastUpdateFailed) {
                            sub.lastUpdated = 0L
                            sub.lastUpdateFailed = false
                            needsSave = true
                        }
                        if (realSub != null && (realSub.subscription.lastUpdated != 0L || realSub.subscription.enabled)) {
                            realSub.subscription.lastUpdated = 0L
                            realSub.subscription.enabled = false
                            realSub.subscription.lastUpdateFailed = false
                            MmkvManager.encodeSubscription(realSub.guid, realSub.subscription)
                        }
                    } else {
                        sub.lastUpdated = realSub?.subscription?.lastUpdated ?: sub.lastUpdated
                        sub.lastUpdateFailed = (realSub?.subscription?.lastUpdateFailed ?: sub.lastUpdateFailed) && sub.enabled
                    }

                    if (sub.targetScenarios.isEmpty()) {
                        val defaultMatch = com.kiktor.v2whitelist.handler.DefaultSubscriptions.PREPOPULATED_SUBS.find { it.id == sub.id }
                        if (defaultMatch != null && defaultMatch.targetScenarios.isNotEmpty()) {
                            sub.targetScenarios = defaultMatch.targetScenarios
                            needsSave = true
                        }
                    }
                }

                // Авто-очистка призрачных подписок (удаленных до фикса бага или битых без URL)
                allSubs.forEach { sub ->
                    if (sub.guid.startsWith("custom_sub_")) {
                        val id = sub.guid.removePrefix("custom_sub_")
                        if (customSubs.none { it.id == id } || sub.subscription.url.isBlank()) {
                            MmkvManager.removeSubscription(sub.guid)
                        }
                    }
                }

                if (needsSave) {
                    if (customSubs.isNotEmpty()) {
                        saveCustomSubs()
                    } else {
                        MmkvManager.removeSettings(AppConfig.PREF_CUSTOM_SUB_URLS)
                    }
                }
            } catch (e: Exception) {
                customSubs.clear()
            }
        }

        // Imported local WireGuard/AmneziaWG profiles are stored as local_awg_
        // subscriptions, not in the remote custom-subscription JSON. Surface them
        // in this same manager so they can be enabled, disabled, and removed.
        MmkvManager.decodeSubscriptions()
            .filter { it.guid.startsWith("local_awg_") }
            .forEach { cache ->
                if (customSubs.none { it.isLocalAwg && it.id == cache.guid }) {
                    customSubs.add(
                        CustomSubItem(
                            id = cache.guid,
                            name = cache.subscription.remarks.ifBlank { "Local WireGuard" },
                            url = getString(R.string.local_awg_profile_label),
                            enabled = cache.subscription.enabled,
                            lastUpdated = 0L,
                            isLocalAwg = true
                        )
                    )
                }
            }
        refreshServerCountsAndSort()
    }

    /**
     * Keep subscription order tied to the number of currently stored servers.
     * Counts include both remote subscription IDs and their custom_sub_ aliases.
     */
    private fun refreshServerCountsAndSort() {
        val counts = HashMap<String, Int>()
        MmkvManager.decodeServerList().forEach { guid ->
            val profile = MmkvManager.decodeServerConfig(guid) ?: return@forEach
            val subId = profile.subscriptionId
            if (subId.isNotBlank()) {
                counts[subId] = (counts[subId] ?: 0) + 1
            }
        }
        customSubs.forEach { item ->
            item.serverCount = (counts[item.id] ?: 0) +
                (counts["custom_sub_${item.id}"] ?: 0)
        }
        customSubs.sortWith(
            compareByDescending<CustomSubItem> { it.serverCount }
                .thenBy { it.name.lowercase(java.util.Locale.ROOT) }
        )
    }

    private fun saveCustomSubs() {
        val remoteCustomSubs = customSubs.filterNot { it.isLocalAwg }
        if (remoteCustomSubs.isEmpty()) {
            MmkvManager.removeSettings(AppConfig.PREF_CUSTOM_SUB_URLS)
        } else {
            MmkvManager.encodeSettings(AppConfig.PREF_CUSTOM_SUB_URLS, JsonUtil.toJson(remoteCustomSubs))
        }
    }

    private fun setupRecyclerView() {
        adapter = CustomSubscriptionAdapter(
            items = customSubs,
            onToggle = { position, isEnabled ->
                val item = customSubs[position]
                item.enabled = isEnabled
                if (item.isLocalAwg) {
                    val localSub = MmkvManager.decodeSubscription(item.id)
                    if (localSub != null) {
                        localSub.enabled = isEnabled
                        MmkvManager.encodeSubscription(item.id, localSub)
                    }
                    SmartConnectManager.cleanVipCacheForFilter()
                    adapter.notifyItemChanged(position)
                    MessageUtil.sendMsg2UI(this, AppConfig.MSG_STATE_RELOAD_SERVER_LIST, "")
                } else {
                    val subId = item.id
                    val guid = "custom_sub_$subId"
                    val allSubs = MmkvManager.decodeSubscriptions()
                val matchingSubs = allSubs.filter { it.guid == guid || it.guid == subId }

                if (!isEnabled) {
                    customSubs[position].lastUpdateFailed = false
                    customSubs[position].lastUpdated = 0L
                    MmkvManager.removeServerViaSubid(guid)
                    MmkvManager.removeServerViaSubid(subId)
                    
                    for (realSub in matchingSubs) {
                        realSub.subscription.lastUpdated = 0L
                        realSub.subscription.enabled = false
                        realSub.subscription.lastUpdateFailed = false
                        MmkvManager.encodeSubscription(realSub.guid, realSub.subscription)
                        MmkvManager.removeServerViaSubid(realSub.guid)
                    }

                    val directSub = MmkvManager.decodeSubscription(guid)
                    if (directSub != null) {
                        directSub.lastUpdated = 0L
                        directSub.enabled = false
                        directSub.lastUpdateFailed = false
                        MmkvManager.encodeSubscription(guid, directSub)
                    }
                    
                    // Обновляем UI, чтобы сразу сбросить "Обновлено N минут назад"
                    rvSubscriptions.post {
                        adapter.notifyItemChanged(position)
                    }
                    // Оповещаем главный экран о перезагрузке списка серверов и обновлении времени
                    MessageUtil.sendMsg2UI(this, AppConfig.MSG_STATE_RELOAD_SERVER_LIST, "")
                } else {
                    for (realSub in matchingSubs) {
                        realSub.subscription.enabled = true
                        MmkvManager.encodeSubscription(realSub.guid, realSub.subscription)
                    }
                    if (matchingSubs.isEmpty()) {
                        val subItem = SubscriptionItem().apply {
                            remarks = customSubs[position].name
                            url = customSubs[position].url
                            filter = customSubs[position].filter
                            sharePercent = customSubs[position].sharePercent
                            enabled = true
                        }
                        MmkvManager.encodeSubscription(guid, subItem)
                    }
                    }
                    saveCustomSubs()
                }
            },
            onDelete = { position ->
                val item = customSubs[position]
                if (item.isLocalAwg) {
                    MmkvManager.removeSubscription(item.id)
                    MmkvManager.removeServerViaSubid(item.id)
                    SmartConnectManager.cleanVipCacheForFilter()
                } else {
                    val subId = item.id
                    val subGuid = "custom_sub_$subId"
                    com.kiktor.v2whitelist.handler.SubscriptionHelper.markSubRemoved(subId)
                    MmkvManager.removeSubscription(subGuid)
                    MmkvManager.removeServerViaSubid(subGuid)
                }
                customSubs.removeAt(position)
                saveCustomSubs()
                adapter.notifyItemRemoved(position)
                updateEmptyState()
                toast(R.string.custom_sub_removed)
            },
            onEdit = { position ->
                val item = customSubs[position]
                if (item.isLocalAwg) {
                    toast(R.string.local_awg_profile_label)
                } else {
                    showAddDialog(item)
                }
            },
            onUpdate = { position ->
                updateSingleSubscription(position)
            },
            onMoveCompleted = {
                saveCustomSubs()
            }
        )

        rvSubscriptions.layoutManager = LinearLayoutManager(this)
        rvSubscriptions.adapter = adapter
        
        val itemTouchHelper = ItemTouchHelper(SimpleItemTouchHelperCallback(adapter))
        itemTouchHelper.attachToRecyclerView(rvSubscriptions)
        
        updateEmptyState()
    }

    private fun updateSingleSubscription(position: Int) {
        if (position !in customSubs.indices) return
        val sub = customSubs[position]
        if (adapter.updatingIds.contains(sub.id)) return

        adapter.updatingIds.add(sub.id)
        adapter.notifyItemChanged(position)

        lifecycleScope.launch {
            val count = withContext(Dispatchers.IO) {
                try {
                    val subId = "custom_sub_${sub.id}"
                    val allSubscriptions = MmkvManager.decodeSubscriptions()
                    val existing = allSubscriptions.find { it.guid == subId || it.guid == sub.id }
                    val cache = if (existing != null) {
                        existing.subscription.remarks = sub.name
                        existing.subscription.url = sub.url
                        existing.subscription.filter = sub.filter
                        existing.subscription.sharePercent = sub.sharePercent
                        existing.subscription.enabled = true
                        MmkvManager.encodeSubscription(subId, existing.subscription)
                        existing
                    } else {
                        val subItem = SubscriptionItem().apply {
                            remarks = sub.name
                            url = sub.url
                            filter = sub.filter
                            sharePercent = sub.sharePercent
                            enabled = true
                        }
                        MmkvManager.encodeSubscription(subId, subItem)
                        com.kiktor.v2whitelist.dto.SubscriptionCache(subId, subItem)
                    }

                    val appContext = applicationContext
                    val onlyViaVpn = MmkvManager.decodeSettingsBool(AppConfig.PREF_UPDATE_SUB_ONLY_VIA_VPN, false)
                    com.kiktor.v2whitelist.handler.SubscriptionHelper.withSubscriptionProxy(appContext, isStartup = false) { proxy ->
                        val isVpnActive = com.kiktor.v2whitelist.handler.NetworkManager.isVpnActive(appContext)
                        if (onlyViaVpn && !com.kiktor.v2whitelist.handler.SubscriptionHelper.canProceedOnlyViaVpn(
                                isVpnActive = isVpnActive,
                                socksPort = proxy.socksPort,
                                allowDirectViaSystemVpn = proxy.allowDirectViaSystemVpn
                            )
                        ) {
                            0
                        } else {
                            com.kiktor.v2whitelist.handler.AngConfigManager.updateConfigViaSub(
                                cache,
                                socksPort = proxy.socksPort,
                                sequential = false,
                                httpPort = proxy.httpPort,
                                allowDirectViaSystemVpn = proxy.allowDirectViaSystemVpn
                            )
                        }
                    }
                } catch (e: Exception) {
                    0
                }
            }

            adapter.updatingIds.remove(sub.id)
            val allSubs = MmkvManager.decodeSubscriptions()
            val realSub = allSubs.find { it.guid == "custom_sub_${sub.id}" || it.guid == sub.id }
            sub.lastUpdated = realSub?.subscription?.lastUpdated ?: System.currentTimeMillis()
            sub.lastUpdateFailed = realSub?.subscription?.lastUpdateFailed ?: (count == 0)
            refreshServerCountsAndSort()
            saveCustomSubs()
            adapter.notifyDataSetChanged()

            MessageUtil.sendMsg2UI(this@CustomSubscriptionsActivity, AppConfig.MSG_STATE_RELOAD_SERVER_LIST, "")
            if (count > 0) {
                toast(getString(R.string.personal_sub_single_updated, sub.name, count))
            } else {
                toast(R.string.sub_update_failed)
            }
        }
    }

    private fun updateEmptyState() {
        if (customSubs.isEmpty()) {
            tvEmpty.visibility = View.VISIBLE
            rvSubscriptions.visibility = View.GONE
        } else {
            tvEmpty.visibility = View.GONE
            rvSubscriptions.visibility = View.VISIBLE
        }
    }

    data class CustomSubItem(
        val id: String,
        var name: String,
        var url: String,
        var filter: String = "",
        var groupRegex: String = "",
        var enabled: Boolean = true,
        var lastUpdated: Long = 0L,
        var sharePercent: Int? = null,
        var lastUpdateFailed: Boolean = false,
        var targetScenarios: List<String> = emptyList(),
        var userModified: Boolean = false,
        var isLocalAwg: Boolean = false,
        @Transient var serverCount: Int = 0
    )
}
