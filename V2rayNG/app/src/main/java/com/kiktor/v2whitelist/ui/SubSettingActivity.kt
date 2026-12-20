package com.kiktor.v2whitelist.ui

import android.annotation.SuppressLint
import android.content.Intent
import android.os.Bundle
import android.net.Uri
import android.provider.OpenableColumns
import android.util.Log
import android.view.LayoutInflater
import android.view.Menu
import android.view.MenuItem
import android.widget.EditText
import androidx.activity.viewModels
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.ItemTouchHelper
import androidx.recyclerview.widget.LinearLayoutManager
import com.kiktor.v2whitelist.AppConfig
import com.kiktor.v2whitelist.R
import com.kiktor.v2whitelist.contracts.BaseAdapterListener
import com.kiktor.v2whitelist.databinding.ActivitySubSettingBinding
import com.kiktor.v2whitelist.databinding.ItemQrcodeBinding
import com.kiktor.v2whitelist.extension.toast
import com.kiktor.v2whitelist.extension.toastError
import com.kiktor.v2whitelist.extension.toastSuccess
import com.kiktor.v2whitelist.handler.AngConfigManager
import com.kiktor.v2whitelist.handler.MmkvManager
import com.kiktor.v2whitelist.helper.SimpleItemTouchHelperCallback
import com.kiktor.v2whitelist.util.QRCodeDecoder
import com.kiktor.v2whitelist.util.Utils
import com.kiktor.v2whitelist.viewmodel.SubscriptionsViewModel
import com.kiktor.v2whitelist.dto.SubscriptionItem
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class SubSettingActivity : BaseActivity() {
    private val binding by lazy { ActivitySubSettingBinding.inflate(layoutInflater) }
    private val ownerActivity: SubSettingActivity
        get() = this
    private val viewModel: SubscriptionsViewModel by viewModels()
    private lateinit var adapter: SubSettingRecyclerAdapter
    private var mItemTouchHelper: ItemTouchHelper? = null
    private val share_method: Array<out String> by lazy {
        resources.getStringArray(R.array.share_sub_method)
    }

    private val importAwgFiles = registerForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isNotEmpty()) importLocalAwgProfiles(uris)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        //setContentView(binding.root)
        setContentViewWithToolbar(binding.root, showHomeAsUp = true, title = getString(R.string.title_sub_setting))

        findViewById<com.google.android.material.button.MaterialButton>(R.id.btn_import_awg_config)
            .setOnClickListener { importAwgFiles.launch(arrayOf("*/*")) }

        adapter = SubSettingRecyclerAdapter(viewModel, ActivityAdapterListener())

        binding.recyclerView.setHasFixedSize(true)
        binding.recyclerView.layoutManager = LinearLayoutManager(this)
        addCustomDividerToRecyclerView(binding.recyclerView, this, R.drawable.custom_divider)
        binding.recyclerView.adapter = adapter

        mItemTouchHelper = ItemTouchHelper(SimpleItemTouchHelperCallback(adapter))
        mItemTouchHelper?.attachToRecyclerView(binding.recyclerView)
    }

    override fun onResume() {
        super.onResume()
        refreshData()
    }

    override fun onCreateOptionsMenu(menu: Menu): Boolean {
        menuInflater.inflate(R.menu.action_sub_setting, menu)
        return true
    }

    override fun onOptionsItemSelected(item: MenuItem) = when (item.itemId) {
        R.id.add_config -> {
            startActivity(Intent(this, SubEditActivity::class.java))
            true
        }

        R.id.sub_update -> {
            showLoading()

            lifecycleScope.launch(Dispatchers.IO) {
                val count = AngConfigManager.updateConfigViaSubAll()
                delay(500L)
                launch(Dispatchers.Main) {
                    if (count > 0) {
                        toastSuccess(R.string.toast_success)
                        refreshData()
                    } else {
                        toastError(R.string.toast_failure)
                    }
                    hideLoading()
                }
            }

            true
        }

        else -> super.onOptionsItemSelected(item)

    }

    private fun importLocalAwgProfiles(uris: List<Uri>) {
        showLoading()
        lifecycleScope.launch(Dispatchers.IO) {
            var imported = 0
            var rejected = 0
            for (uri in uris) {
                var importedGuid: String? = null
                var subId: String? = null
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

                    // Parse and validate the complete file before creating either the
                    // subscription row or its server profile. This avoids ghost entries.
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

                    val localSubId = "local_awg_${UUID.randomUUID().toString().replace("-", "")}"
                    subId = localSubId
                    profile.remarks = displayName
                    profile.subscriptionId = localSubId
                    profile.description = AngConfigManager.generateDescription(profile)
                    importedGuid = MmkvManager.encodeServerConfig("", profile)
                    // Store a recovery copy under the stable subscription ID as well:
                    // disabling a local subscription removes its server row, but must not
                    // destroy the imported config needed when the user enables it again.
                    MmkvManager.encodeServerRaw(importedGuid!!, normalized)
                    MmkvManager.encodeServerRaw(localSubId, normalized)

                    val subscription = SubscriptionItem().apply {
                        remarks = displayName
                        url = ""
                        enabled = true
                        autoUpdate = false
                    }
                    MmkvManager.encodeSubscription(localSubId, subscription)
                    imported++
                } catch (e: Exception) {
                    importedGuid?.let { MmkvManager.removeServer(it) }
                    subId?.let { MmkvManager.removeSubscription(it) }
                    rejected++
                    Log.e(AppConfig.TAG, "Failed to import local WireGuard/WARP config", e)
                }
            }
            launch(Dispatchers.Main) {
                hideLoading()
                refreshData()
                if (imported > 0) toastSuccess(getString(R.string.local_awg_import_success, imported))
                if (rejected > 0) toast(getString(R.string.local_awg_import_rejected, rejected))
            }
        }
    }

    private fun showRenameLocalAwgDialog(guid: String) {
        val subscription = MmkvManager.decodeSubscription(guid) ?: return
        val input = EditText(this).apply {
            setSingleLine(true)
            setText(subscription.remarks)
            setSelection(text.length)
        }
        AlertDialog.Builder(this)
            .setTitle(R.string.sub_setting_remarks)
            .setView(input)
            .setPositiveButton(android.R.string.ok) { _, _ ->
                val newName = input.text.toString().trim()
                if (newName.isBlank()) {
                    toast(R.string.sub_setting_remarks)
                    return@setPositiveButton
                }
                subscription.remarks = newName
                MmkvManager.encodeSubscription(guid, subscription)
                // Keep the subscription label and its imported server entries in sync.
                MmkvManager.decodeServerList().forEach { serverGuid ->
                    val profile = MmkvManager.decodeServerConfig(serverGuid) ?: return@forEach
                    if (profile.subscriptionId == guid && profile.remarks != newName) {
                        profile.remarks = newName
                        MmkvManager.encodeServerConfig(serverGuid, profile)
                    }
                }
                refreshData()
            }
            .setNegativeButton(android.R.string.cancel, null)
            .show()
    }

    @SuppressLint("NotifyDataSetChanged")
    fun refreshData() {
        viewModel.reload()
        adapter.notifyDataSetChanged()
    }

    private inner class ActivityAdapterListener : BaseAdapterListener {
        override fun onEdit(guid: String, position: Int) {
            if (guid.startsWith("local_awg_")) {
                showRenameLocalAwgDialog(guid)
            } else {
                startActivity(
                    Intent(ownerActivity, SubEditActivity::class.java)
                        .putExtra("subId", guid)
                )
            }
        }

        override fun onRemove(guid: String, position: Int) {
            if (MmkvManager.decodeSettingsBool(AppConfig.PREF_CONFIRM_REMOVE)) {
                AlertDialog.Builder(ownerActivity)
                    .setMessage(R.string.del_config_comfirm)
                    .setPositiveButton(android.R.string.ok) { _, _ ->
                        viewModel.remove(guid)
                        refreshData()
                    }
                    .setNegativeButton(android.R.string.cancel, null)
                    .show()
            } else {
                viewModel.remove(guid)
                refreshData()
            }
        }

        override fun onShare(url: String) {
            AlertDialog.Builder(ownerActivity)
                .setItems(share_method.asList().toTypedArray()) { _, i ->
                    try {
                        when (i) {
                            0 -> {
                                val ivBinding =
                                    ItemQrcodeBinding.inflate(LayoutInflater.from(ownerActivity))
                                ivBinding.ivQcode.setImageBitmap(
                                    QRCodeDecoder.createQRCode(
                                        url

                                    )
                                )
                                AlertDialog.Builder(ownerActivity).setView(ivBinding.root).show()
                            }

                            1 -> {
                                Utils.setClipboard(ownerActivity, url)
                            }

                            else -> ownerActivity.toast("else")
                        }
                    } catch (e: Exception) {
                        Log.e(AppConfig.TAG, "Share subscription failed", e)
                    }
                }.show()
        }

        override fun onRefreshData() {
            refreshData()
        }
    }
}
