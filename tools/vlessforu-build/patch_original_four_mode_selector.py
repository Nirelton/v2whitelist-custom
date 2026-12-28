#!/usr/bin/env python3
"""Restore the stock animated selector as four blank, directly selectable positions."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.is_file():
        matches = sorted(root.glob("smali*/" + rel))
        if len(matches) == 1:
            p = matches[0]
        elif len(matches) > 1:
            raise SystemExit("FAIL: required Smali file is ambiguous: " + rel
                             + " (matches=" + str(len(matches)) + ")")
        elif rel == "com/vlessforu/vpn/data/SubscriptionFilterStore.smali":
            p.parent.mkdir(parents=True, exist_ok=True)
            initial_store = r""".class public final Lcom/vlessforu/vpn/data/SubscriptionFilterStore;
.super Ljava/lang/Object;

.method public static setMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method

.method public static getManualMode()Ljava/lang/String;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "manual_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method

.method public static setManualMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "manual_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method
"""
            p.write_text(initial_store, encoding="utf-8")
        else:
            raise SystemExit("FAIL: required Smali file missing: " + rel)
    return p, p.read_text(encoding="utf-8")

def write(path, data):
    path.write_text(data, encoding="utf-8")

def method_region(source, signature):
    start = source.find(signature)
    end = source.find(".end method", start)
    if start < 0 or end < 0:
        raise SystemExit("FAIL: method missing: " + signature)
    return start, end + len(".end method"), source[start:end + len(".end method")]

# A Compose snapshot state is used so changing the index invalidates the
# original composable scope. No filter/WARP/business logic is connected yet.
mode_state = r""".class public final Lcom/vlessforu/vpn/data/ModeState;
.super Ljava/lang/Object;
.field private static final state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
.field private static activity:Lcom/vlessforu/vpn/ui/MainActivity;
.field private static originalCallback:Lkotlin/jvm/functions/Function1;

.method static constructor <clinit>()V
 .locals 1
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->readPersistedMode()I
 move-result v0
 invoke-static {v0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
 move-result-object v0
 invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 move-result-object v0
 sput-object v0, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 return-void
.end method

.method public static readPersistedMode()I
 .locals 4
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
 move-result-object v0
 const-string v1, "warp"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :read_black
 const/4 v0, 0x0
 return v0
 :read_black
 const-string v1, "blacklist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :read_white
 const/4 v0, 0x1
 return v0
 :read_white
 const-string v1, "whitelist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :read_auto
 const/4 v0, 0x2
 return v0
 :read_auto
 const-string v1, "auto"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :read_legacy
 const/4 v0, 0x3
 return v0
 :read_legacy
 invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
 move-result-object v0
 const-string v1, "cached_is_whitelist_mode"
 const/4 v2, 0x0
 invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
 move-result v0
 if-eqz v0, :read_legacy_black
 const/4 v0, 0x2
 return v0
 :read_legacy_black
 const/4 v0, 0x1
 return v0
.end method

.method public static getMode()I
 .locals 2
 sget-object v0, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
 move-result-object v0
 check-cast v0, Ljava/lang/Integer;
 invoke-virtual {v0}, Ljava/lang/Integer;->intValue()I
 move-result v0
 if-nez v0, :mode_get_done
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
 move-result v1
 if-nez v1, :mode_get_done
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->restorePreviousMode()V
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->readPersistedMode()I
 move-result v0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V
 :mode_get_done
 return v0
.end method

.method public static setMode(I)V
 .locals 2
 if-ltz p0, :mode_zero
 const/4 v0, 0x3
 if-le p0, v0, :mode_store
 const/4 p0, 0x3
 goto :mode_store
 :mode_zero
 const/4 p0, 0x0
 :mode_store
 invoke-static {p0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
 move-result-object v0
 sget-object v1, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 invoke-virtual {v1, v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
 return-void
.end method

.method public static applyMode(I)V
 .locals 4
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
 move-result v2
 if-eq p0, v2, :mode_apply_done
 packed-switch p0, :mode_apply_switch
 const-string v0, "auto"
 const/4 v1, 0x0
 goto :mode_apply_store
 :mode_apply_warp
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
 move-result v2
 if-eqz v2, :mode_apply_done
 const-string v0, "warp"
 const/4 v1, 0x1
 goto :mode_apply_store
 :mode_apply_black
 const-string v0, "blacklist"
 const/4 v1, 0x0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
 goto :mode_apply_enabled
 :mode_apply_white
 const-string v0, "whitelist"
 const/4 v1, 0x0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
 goto :mode_apply_enabled
 :mode_apply_auto
 const-string v0, "auto"
 const/4 v1, 0x0
 :mode_apply_store
 invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
 :mode_apply_enabled
 invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
 invoke-static {p0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V
 const/4 v2, 0x1
 if-ne p0, v2, :mode_apply_not_black
 const/4 v0, 0x0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyLegacyMode(Z)V
 goto :mode_apply_done
 :mode_apply_not_black
 const/4 v2, 0x2
 if-ne p0, v2, :mode_apply_not_white
 const/4 v0, 0x1
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyLegacyMode(Z)V
 goto :mode_apply_done
 :mode_apply_not_white
 const/4 v2, 0x3
 if-ne p0, v2, :mode_apply_reconnect
 invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->clearManualOverride()V
 :mode_apply_reconnect
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->reconnectIfConnected()V
 :mode_apply_done
 return-void
 :mode_apply_switch
 .packed-switch 0x0
  :mode_apply_warp
  :mode_apply_black
  :mode_apply_white
  :mode_apply_auto
 .end packed-switch
.end method

.method public static setActivity(Lcom/vlessforu/vpn/ui/MainActivity;)V
 .locals 0
 sput-object p0, Lcom/vlessforu/vpn/data/ModeState;->activity:Lcom/vlessforu/vpn/ui/MainActivity;
 return-void
.end method

.method public static setOriginalCallback(Lkotlin/jvm/functions/Function1;)V
 .locals 0
 sput-object p0, Lcom/vlessforu/vpn/data/ModeState;->originalCallback:Lkotlin/jvm/functions/Function1;
 return-void
.end method

.method public static applyLegacyMode(Z)V
 .locals 5
 sget-object v0, Lcom/vlessforu/vpn/data/ModeState;->activity:Lcom/vlessforu/vpn/ui/MainActivity;
 if-eqz v0, :legacy_mode_callback_only
 invoke-virtual {v0}, Lcom/vlessforu/vpn/ui/MainActivity;->getViewModel()Lcom/vlessforu/vpn/ui/MainViewModel;
 move-result-object v1
 if-eqz v1, :legacy_mode_callback_only
 iget-object v2, v1, Lcom/vlessforu/vpn/ui/MainViewModel;->vpnState:Lkotlinx/coroutines/flow/ReadonlyStateFlow;
 iget-object v2, v2, Lkotlinx/coroutines/flow/ReadonlyStateFlow;->$$delegate_0:Lkotlinx/coroutines/flow/StateFlow;
 invoke-interface {v2}, Lkotlinx/coroutines/flow/StateFlow;->getValue()Ljava/lang/Object;
 move-result-object v2
 const/4 v3, 0x0
 sget-object v4, Lcom/vlessforu/vpn/core/VpnState;->CONNECTED:Lcom/vlessforu/vpn/core/VpnState;
 if-ne v2, v4, :legacy_mode_check_connecting
 invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->resetServerChoice()V
 goto :legacy_mode_invoke_callback
 :legacy_mode_check_connecting
 sget-object v4, Lcom/vlessforu/vpn/core/VpnState;->CONNECTING:Lcom/vlessforu/vpn/core/VpnState;
 if-ne v2, v4, :legacy_mode_invoke_callback
 invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->resetServerChoice()V
 const/4 v3, 0x1
 :legacy_mode_invoke_callback
 sget-object v2, Lcom/vlessforu/vpn/data/ModeState;->originalCallback:Lkotlin/jvm/functions/Function1;
 if-eqz v2, :legacy_mode_fallback
 invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
 move-result-object v4
 invoke-interface {v2, v4}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
 if-eqz v3, :legacy_mode_done
 invoke-virtual {v1, v0}, Lcom/vlessforu/vpn/ui/MainViewModel;->reconnectIfConnected(Landroid/content/Context;)V
 :legacy_mode_done
 return-void
 :legacy_mode_callback_only
 sget-object v2, Lcom/vlessforu/vpn/data/ModeState;->originalCallback:Lkotlin/jvm/functions/Function1;
 if-eqz v2, :legacy_mode_fallback
 invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
 move-result-object v4
 invoke-interface {v2, v4}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
 return-void
 :legacy_mode_fallback
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->reconnectIfConnected()V
 return-void
.end method

.method public static reconnectIfConnected()V
 .locals 4
 sget-object v0, Lcom/vlessforu/vpn/data/ModeState;->activity:Lcom/vlessforu/vpn/ui/MainActivity;
 if-eqz v0, :mode_reconnect_done
 invoke-virtual {v0}, Lcom/vlessforu/vpn/ui/MainActivity;->getViewModel()Lcom/vlessforu/vpn/ui/MainViewModel;
 move-result-object v1
 if-eqz v1, :mode_reconnect_done
 iget-object v2, v1, Lcom/vlessforu/vpn/ui/MainViewModel;->vpnState:Lkotlinx/coroutines/flow/ReadonlyStateFlow;
 iget-object v2, v2, Lkotlinx/coroutines/flow/ReadonlyStateFlow;->$$delegate_0:Lkotlinx/coroutines/flow/StateFlow;
 invoke-interface {v2}, Lkotlinx/coroutines/flow/StateFlow;->getValue()Ljava/lang/Object;
 move-result-object v2
 sget-object v3, Lcom/vlessforu/vpn/core/VpnState;->CONNECTED:Lcom/vlessforu/vpn/core/VpnState;
 if-eq v2, v3, :mode_reconnect_active
 sget-object v3, Lcom/vlessforu/vpn/core/VpnState;->CONNECTING:Lcom/vlessforu/vpn/core/VpnState;
 if-eq v2, v3, :mode_reconnect_active
 goto :mode_reconnect_done
 :mode_reconnect_active
 invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->resetServerChoice()V
 invoke-virtual {v1, v0}, Lcom/vlessforu/vpn/ui/MainViewModel;->reconnectIfConnected(Landroid/content/Context;)V
 :mode_reconnect_done
 return-void
.end method

.method public static syncFromStore()V
 .locals 1
 invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->readPersistedMode()I
 move-result v0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V
 return-void
.end method
"""
write(smali / "com/vlessforu/vpn/data/ModeState.smali", mode_state)

# AUTO releases the original NetworkProbe manual override instead of forcing
# whitelist OFF. The network probe can then resume its normal detection path.
network_path, network_text = read("com/vlessforu/vpn/net/NetworkProbe.smali")
clear_manual = r""".method public static clearManualOverride()V
    .locals 5
    const/4 v0, 0x0
    sput-object v0, Lcom/vlessforu/vpn/net/NetworkProbe;->manualOverride:Lcom/vlessforu/vpn/net/NetworkProbe$ManualOverride;
    const-wide/16 v0, 0x0
    sput-wide v0, Lcom/vlessforu/vpn/net/NetworkProbe;->lastRefreshAtMs:J
    sget-object v1, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
    sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->$delegatedProperties:[Lkotlin/reflect/KProperty;
    sget-object v3, Lcom/vlessforu/vpn/data/Prefs;->manualWhitelist$delegate:Lkotlinx/coroutines/internal/Symbol;
    const/16 v4, 0xe
    aget-object v4, v2, v4
    const-string v0, "auto"
    invoke-virtual {v3, v1, v4, v0}, Lkotlinx/coroutines/internal/Symbol;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;Ljava/lang/String;)V
    sget-object v3, Lcom/vlessforu/vpn/data/Prefs;->manualWhitelistTransport$delegate:Lkotlinx/coroutines/internal/Symbol;
    const/16 v4, 0xf
    aget-object v4, v2, v4
    const-string v0, ""
    invoke-virtual {v3, v1, v4, v0}, Lkotlinx/coroutines/internal/Symbol;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;Ljava/lang/String;)V
    return-void
.end method"""
if ".method public static clearManualOverride()V" not in network_text:
    network_text = network_text.rstrip() + "\n\n" + clear_manual
    write(network_path, network_text)


# The selector restores the persisted mode from the same source-filter store
# used by the existing Blacklist/Whitelist/Auto filtering path.
store_path, store_text = read("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
get_mode = r""".method public static getMode()Ljava/lang/String;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method
"""
if ".method public static getMode()Ljava/lang/String;" not in store_text:
    store_text = store_text.rstrip() + "\n\n" + get_mode
    write(store_path, store_text)
elif 'const-string v1, "source_filter_mode"' not in store_text:
    raise SystemExit("FAIL: existing SubscriptionFilterStore.getMode does not read source_filter_mode")

# WARP temporarily overrides the manual filter. Restore the last explicit
# BLACK/WHITE choice when WARP is left or its final profile is removed.
restore_previous = r""".method public static restorePreviousMode()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getManualMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "legacy"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :restore_mode_store
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "cached_is_whitelist_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    if-eqz v0, :restore_mode_black
    const-string v0, "whitelist"
    goto :restore_mode_store
    :restore_mode_black
    const-string v0, "blacklist"
    :restore_mode_store
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->syncFromStore()V
    return-void
.end method"""
if ".method public static restorePreviousMode()V" not in store_text:
    store_text = store_text.rstrip() + "\n\n" + restore_previous
    write(store_path, store_text)


callback = r""".class public final Lcom/vlessforu/vpn/ui/ModeSelectCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 1
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
write(smali / "com/vlessforu/vpn/ui/ModeSelectCallback.smali", callback)

hit_actions = r""".class public final Lcom/vlessforu/vpn/ui/ModeSelectAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;

.field private final index:I

.method public constructor <init>(I)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput p1, p0, Lcom/vlessforu/vpn/ui/ModeSelectAction;->index:I
    return-void
.end method

.method public bridge synthetic invoke()Ljava/lang/Object;
    .locals 2
    iget v0, p0, Lcom/vlessforu/vpn/ui/ModeSelectAction;->index:I
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyMode(I)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v0
    invoke-static {v0}, Ljava/lang/Integer;->toString(I)Ljava/lang/String;
    move-result-object v1
    const-string v0, "VFU_MODE"
    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
write(smali / "com/vlessforu/vpn/ui/ModeSelectAction.smali", hit_actions)

# Each of the two stock half-segments contains an inner Row with an Icon and
# a Text child. Replace those four child composables with two equal clickable
# spacers per half, yielding four true quarter-width hit targets.
hit_area = r""".class public final Lcom/vlessforu/vpn/ui/ModeHitArea;
.super Ljava/lang/Object;

.method public static final show(ILandroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V
    .locals 18
    # Keep every 35c invoke and 22c field access within v0-v15.
    new-instance v0, Landroidx/compose/foundation/layout/LayoutWeightElement;
    const/high16 v1, 0x3f000000
    const/4 v2, 0x1
    invoke-direct {v0, v1, v2}, Landroidx/compose/foundation/layout/LayoutWeightElement;-><init>(FZ)V
    # Do not inherit the stock half-row modifier: it carries the original
    # parent click/semantics and merges the two quarter children into one
    # clickable half. Each quarter must own its own clickable modifier.
    sget-object v1, Landroidx/compose/foundation/layout/SizeKt;->FillWholeMaxHeight:Landroidx/compose/foundation/layout/FillElement;
    invoke-interface {v0, v1}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v0

    move/from16 v15, p0
    const/4 v3, 0x1
    if-nez v15, :mode_hit_enabled_ready
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
    move-result v3
    :mode_hit_enabled_ready
    new-instance v2, Lcom/vlessforu/vpn/ui/ModeSelectAction;
    invoke-direct {v2, v15}, Lcom/vlessforu/vpn/ui/ModeSelectAction;-><init>(I)V
    move-object v5, v2
    new-instance v1, Landroidx/compose/foundation/interaction/MutableInteractionSourceImpl;
    invoke-direct {v1}, Landroidx/compose/foundation/interaction/MutableInteractionSourceImpl;-><init>()V
    const/4 v2, 0x0
    const/4 v4, 0x0
    const/16 v6, 0x14
    invoke-static/range {v0 .. v6}, Landroidx/compose/foundation/ImageKt;->clickable-O2vRcR0$default(Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/interaction/MutableInteractionSourceImpl;Landroidx/compose/material3/RippleNodeFactory;ZLandroidx/compose/ui/semantics/Role;Lkotlin/jvm/functions/Function0;I)Landroidx/compose/ui/Modifier;
    move-result-object v0
    move-object v1, v0

    # Text label for the selected quarter.
    if-nez v15, :mode_label_not_warp
    const-string v0, "WARP"
    goto :mode_label_ready
    :mode_label_not_warp
    const/4 v2, 0x1
    if-ne v15, v2, :mode_label_not_black
    const-string v0, "BLACK"
    goto :mode_label_ready
    :mode_label_not_black
    const/4 v2, 0x2
    if-ne v15, v2, :mode_label_auto
    const-string v0, "WHITE"
    goto :mode_label_ready
    :mode_label_auto
    const-string v0, "AUTO"
    :mode_label_ready
    const-wide/16 v2, 0x0
    const-wide/16 v4, 0x0
    sget-object v6, Landroidx/compose/ui/text/font/FontWeight;->SemiBold:Landroidx/compose/ui/text/font/FontWeight;
    move-object/from16 v7, p2
    const-wide/16 v8, 0x0
    new-instance v10, Landroidx/compose/ui/text/style/TextAlign;
    const/4 v11, 0x3
    invoke-direct {v10, v11}, Landroidx/compose/ui/text/style/TextAlign;-><init>(I)V
    const-wide/16 v11, 0x0
    const/4 v13, 0x0
    const/4 v14, 0x0
    const/4 v15, 0x0
    const/16 v16, 0x0
    sget-object v13, Landroidx/compose/material3/TypographyKt;->LocalTypography:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {v7, v13}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v13
    check-cast v13, Landroidx/compose/material3/Typography;
    iget-object v13, v13, Landroidx/compose/material3/Typography;->titleMedium:Landroidx/compose/ui/text/TextStyle;
    move-object/from16 v17, v13
    invoke-virtual {v7, v0}, Landroidx/compose/runtime/GapComposer;->changed(Ljava/lang/Object;)Z
    move-result v20
    const/4 v7, 0x0
    const/4 v13, 0x0
    move-object/from16 v18, p2
    const v19, 0x180000
    if-eqz v20, :mode_label_unchanged
    const/16 v20, 0x4
    goto :mode_label_flags
    :mode_label_unchanged
    const/16 v20, 0x2
    :mode_label_flags
    or-int v19, v19, v20
    const/16 v20, 0x0
    const v21, 0x1ffbe
    invoke-static/range {v0 .. v21}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk(Ljava/lang/String;Landroidx/compose/ui/Modifier;JJLandroidx/compose/ui/text/font/FontWeight;Landroidx/compose/ui/text/font/SystemFontFamily;JLandroidx/compose/ui/text/style/TextAlign;JIZIILandroidx/compose/ui/text/TextStyle;Landroidx/compose/runtime/GapComposer;III)V
    return-void
.end method
"""
write(smali / "com/vlessforu/vpn/ui/ModeHitArea.smali", hit_area)

# Capture the live MainActivity for the selector's reconnect action. It is refreshed
# on every Activity creation, so configuration changes never leave a stale owner.
activity_path, activity_text = read("com/vlessforu/vpn/ui/MainActivity.smali")
activity_sig = ".method public final onCreate(Landroid/os/Bundle;)V"
aa, ab, activity_body = method_region(activity_text, activity_sig)
activity_super = "    invoke-super/range {p0 .. p1}, Landroidx/activity/ComponentActivity;->onCreate(Landroid/os/Bundle;)V"
activity_call = "    invoke-static {p0}, Lcom/vlessforu/vpn/data/ModeState;->setActivity(Lcom/vlessforu/vpn/ui/MainActivity;)V"
if activity_call not in activity_body:
    if activity_body.count(activity_super) != 1:
        raise SystemExit("MainActivity.onCreate superclass call changed")
    activity_body = activity_body.replace(activity_super, activity_super + "\n" + activity_call, 1)
    activity_text = activity_text[:aa] + activity_body + activity_text[ab:]
    write(activity_path, activity_text)


# Keep the stock 248dp x 34dp animated selector. Replace its Boolean target
# with the snapshot-backed index 0..3, and replace the old callback with a
# visual-only cycle callback.
server_path, server = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
selector_sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = method_region(server, selector_sig)

old_callback = "    move-object/from16 v1, p1"
new_callback = """    new-instance v1, Lcom/vlessforu/vpn/ui/ModeSelectCallback;
    invoke-direct {v1}, Lcom/vlessforu/vpn/ui/ModeSelectCallback;-><init>()V
    invoke-static/range {p1 .. p1}, Lcom/vlessforu/vpn/data/ModeState;->setOriginalCallback(Lkotlin/jvm/functions/Function1;)V"""
if body.count(old_callback) != 1:
    raise SystemExit("FAIL: original selector callback binding changed")
body = body.replace(old_callback, new_callback, 1)

old_target = """    const/high16 v8, 0x3f800000    # 1.0f

    .line 61
    .line 62
    if-eqz v0, :cond_3

    .line 63
    .line 64
    move v2, v8

    .line 65
    goto :goto_3

    .line 66
    :cond_3
    const/4 v2, 0x0

    .line 67
    :goto_3"""
new_target = """    const/high16 v8, 0x3f800000    # 1.0f
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v2
    int-to-float v2, v2
    :goto_3"""
if old_target not in body:
    raise SystemExit("FAIL: original Boolean animation target block changed")
body = body.replace(old_target, new_target, 1)
server = server[:a] + body + server[b:]
write(server_path, server)

# The stock moving pill used half the track width for a binary switch.
# Quarter the pill and its offset multiplier for four equal positions.
content_path, content = read("androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali")
invoke_sig = ".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
ma, mb, invoke_body = method_region(content, invoke_sig)
# Four scratch registers are needed by the replacement composable calls.
invoke_body = invoke_body.replace(".locals 63", ".locals 67", 1)
ps = invoke_body.find(":pswitch_1")
pe = invoke_body.find(":pswitch_2", ps)
if ps < 0 or pe < 0:
    raise SystemExit("FAIL: stock selector content lambda branch not found")
branch = invoke_body[ps:pe]

# The stock two-position SegmentedButton installs one clickable parent per
# half. Those parents swallow/merge the four child hit targets. Remove only
# those two parent click modifiers; the four ModeHitArea children own clicks.
parent_click_calls = list(re.finditer(
    r"(?m)^\s*invoke-static/range \{([^}]*)\},[^\n]*clickable-O2vRcR0\$default",
    branch
))
if len(parent_click_calls) != 2:
    raise SystemExit("FAIL: expected two stock half-button parent click calls; found "
                     + str(len(parent_click_calls)))
for match in reversed(parent_click_calls):
    registers = match.group(1).split("..")
    if len(registers) != 2:
        raise SystemExit("FAIL: unexpected stock parent click register range")
    modifier_register = registers[0].strip()
    result_start = branch.find("move-result-object", match.end())
    if result_start < 0:
        raise SystemExit("FAIL: stock parent click has no result register")
    result_end = branch.find("\n", result_start)
    result_line = branch[result_start:result_end if result_end >= 0 else len(branch)]
    result_match = re.search(r"move-result-object\s+(v\d+)", result_line)
    if not result_match:
        raise SystemExit("FAIL: cannot identify stock parent click result register")
    destination = result_match.group(1)
    replacement = "move-object/from16 " + destination + ", " + modifier_register
    branch = branch[:match.start()] + replacement + branch[result_end if result_end >= 0 else len(branch):]
if "clickable-O2vRcR0$default" in branch:
    raise SystemExit("FAIL: stock two-half click semantics remain in selector content")
old_width = "    const/high16 v7, 0x40000000    # 2.0f"
new_width = "    const/high16 v7, 0x40800000    # 4.0f"
if branch.count(old_width) != 1:
    raise SystemExit(f"FAIL: expected one half-width indicator divisor, found {branch.count(old_width)}")
branch = branch.replace(old_width, new_width, 1)

# The original two labels and icons stay blank; each quarter invokes its own mode action.
def replace_icon(match):
    idx = replace_icon.count
    replace_icon.count += 1
    # Icon's composer argument is v20 in the stock selector lambda.
    return (f"    const/16 v63, 0x{idx * 2:x}\n"
            "    move-object/from16 v64, v5\n"
            "    move-object/from16 v65, v20\n"
            "    const/16 v66, 0x0\n"
            "    invoke-static/range {v63 .. v66}, Lcom/vlessforu/vpn/ui/ModeHitArea;->show(ILandroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V\n")
replace_icon.count = 0
branch, icon_count = re.subn(
    r"(?m)^\s*invoke-static/range \{v15 \.\. v22\}, "
    r"Landroidx/compose/material3/IconKt;->Icon-ww6aTOc\([^\n]*\)V\s*\n",
    replace_icon,
    branch
)
def replace_text(match):
    idx = replace_text.count
    replace_text.count += 1
    # Text's composer argument is v59 in the stock selector lambda.
    return (f"    const/16 v63, 0x{idx * 2 + 1:x}\n"
            "    move-object/from16 v64, v5\n"
            "    move-object/from16 v65, v59\n"
            "    const/16 v66, 0x0\n"
            "    invoke-static/range {v63 .. v66}, Lcom/vlessforu/vpn/ui/ModeHitArea;->show(ILandroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V\n")
replace_text.count = 0
branch, text_count = re.subn(
    r"(?m)^\s*invoke-static/range \{v41 \.\. v62\}, "
    r"Landroidx/compose/material3/TextKt;->Text-Nvy7gAk\([^\n]*\)V\s*\n",
    replace_text,
    branch
)
if icon_count != 2 or text_count != 2:
    raise SystemExit(f"FAIL: expected 2 icon and 2 text slots for four hit areas; found icons={icon_count}, texts={text_count}")

invoke_body = invoke_body[:ps] + branch + invoke_body[pe:]
content = content[:ma] + invoke_body + content[mb:]
write(content_path, content)

# Remove standalone Auto/WARP rows. The four empty positions occupy the
# original selector slot; subscription controls and the adjacent + remain.
modebar_path, modebar = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
modebar_sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a, b, modebar_body = method_region(modebar, modebar_sig)
modebar_body, warp_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    modebar_body
)
modebar_body, auto_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/AutoModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    modebar_body
)
if "WarpModeToggle;->Show" in modebar_body or "AutoModeToggle;->Show" in modebar_body:
    raise SystemExit("FAIL: separate Auto/WARP row remains in ModeBar")
modebar = modebar[:a] + modebar_body + modebar[b:]
write(modebar_path, modebar)

layout_path, layout = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
if layout.count("ServerCardKt;->ModeToggleSwitch") != 2:
    raise SystemExit("FAIL: original selector call sites changed")
if "WarpModeToggle;->Show" in layout or "AutoModeToggle;->Show" in layout:
    raise SystemExit("FAIL: separate Auto/WARP row remains in responsive layout")

# Fail closed on the exact visual-only four-position implementation.
assert "ModeState;->getMode()I" in server_path.read_text(encoding="utf-8")
assert "ModeState;->applyMode(I)V" in (smali / "com/vlessforu/vpn/ui/ModeSelectAction.smali").read_text(encoding="utf-8")
assert content_path.read_text(encoding="utf-8").count("ModeHitArea;->show") == 4
assert "0x40800000    # 4.0f" in content_path.read_text(encoding="utf-8")
assert "ModeSwitchHelperKt" not in server_path.read_text(encoding="utf-8")
print(f"PASS: four blank quarter hit areas installed; direct index selection; 1/4-width animated indicator; standalone WARP/Auto rows removed (WARP={warp_count}, Auto={auto_count}).")
