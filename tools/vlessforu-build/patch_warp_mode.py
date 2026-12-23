#!/usr/bin/env python3
"""Add an explicit WARP/VPN scan target, include local file imports, and harden recovery."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected smali file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def write(p, s):
    p.write_text(s, encoding="utf-8")

# 1) Persisted WARP/VPN scan-target preference.
p, s = read("com/vlessforu/vpn/data/Prefs.smali")
field = ".field public static final warpMode$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"
if field not in s:
    anchor = ".field public static final scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"
    if anchor not in s:
        raise SystemExit("ScanAllSubscriptions preference anchor missing")
    s = s.replace(anchor, anchor + "\n" + field, 1)
    anchor = "    sput-object v0, Lcom/vlessforu/vpn/data/Prefs;->scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"
    init = anchor + """
    new-instance v0, Lcom/vlessforu/vpn/data/Prefs$bool$1;
    const-string v2, "warp_scan_mode"
    const/4 v3, 0x0
    invoke-direct {v0, v2, v3}, Lcom/vlessforu/vpn/data/Prefs$bool$1;-><init>(Ljava/lang/String;Z)V
    sput-object v0, Lcom/vlessforu/vpn/data/Prefs;->warpMode$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"""
    if anchor not in s:
        raise SystemExit("ScanAllSubscriptions preference initializer missing")
    s = s.replace(anchor, init, 1)
    write(p, s)

# Compose-observable preference bridge and WireGuard/WARP classifier.
warp_class = """ .class public final Lcom/vlessforu/vpn/data/WarpMode;
.super Ljava/lang/Object;
.field private static final enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
.method static constructor <clinit>()V
 .locals 4
 sget-object v0, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
 sget-object v1, Lcom/vlessforu/vpn/data/Prefs;->warpMode$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;
 sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
 const/4 v3, 0x3
 aget-object v2, v2, v3
 invoke-virtual {v1, v0, v2}, Lcom/vlessforu/vpn/data/Prefs$bool$1;->getValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;)Ljava/lang/Boolean;
 move-result-object v0
 invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 move-result-object v0
 sput-object v0, Lcom/vlessforu/vpn/data/WarpMode;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 return-void
.end method
.method public static isEnabled()Z
 .locals 1
 sget-object v0, Lcom/vlessforu/vpn/data/WarpMode;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
 move-result-object v0
 check-cast v0, Ljava/lang/Boolean;
 invoke-virtual {v0}, Ljava/lang/Boolean;->booleanValue()Z
 move-result v0
 return v0
.end method
.method public static setEnabled(Z)V
 .locals 4
 sget-object v0, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
 sget-object v1, Lcom/vlessforu/vpn/data/Prefs;->warpMode$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;
 sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
 const/4 v3, 0x3
 aget-object v2, v2, v3
 invoke-virtual {v1, v0, v2, p0}, Lcom/vlessforu/vpn/data/Prefs$bool$1;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;Z)V
 invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
 move-result-object v0
 sget-object v1, Lcom/vlessforu/vpn/data/WarpMode;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 invoke-virtual {v1, v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
 return-void
.end method
.method public static isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 .locals 2
 if-eqz p0, :not_warp
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getProtocol()Ljava/lang/String;
 move-result-object v0
 if-eqz v0, :not_warp
 const-string v1, "wireguard"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v1
 if-nez v1, :is_warp
 const-string v1, "amneziawg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v1
 if-nez v1, :is_warp
 const-string v1, "awg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v1
 if-nez v1, :is_warp
 const-string v1, "warp"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v1
 if-nez v1, :is_warp
 :not_warp
 const/4 v0, 0x0
 return v0
 :is_warp
 const/4 v0, 0x1
 return v0
.end method
.method public static isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z
 .locals 2
 iget-object v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->plan:Lcom/vlessforu/vpn/core/TunnelPlan;
 if-eqz v0, :not_active_warp
 invoke-virtual {v0}, Lcom/vlessforu/vpn/core/TunnelPlan;->getPrimary()Lcom/vlessforu/vpn/core/ServerProfile;
 move-result-object v1
 invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpMode;->isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v0
 return v0
 :not_active_warp
 const/4 v0, 0x0
 return v0
.end method
"""
warp_class = warp_class.lstrip()
p = smali / "com/vlessforu/vpn/data/WarpMode.smali"
if not p.exists():
    p.parent.mkdir(parents=True, exist_ok=True)
    write(p, warp_class)

callback = """.class public final Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.method public constructor <init>()V
 .locals 0
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
 .locals 1
 check-cast p1, Ljava/lang/Boolean;
 invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
 move-result v0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 return-object v0
.end method
"""
p = smali / "com/vlessforu/vpn/ui/WarpModeToggleCallback.smali"
if not p.exists():
    p.parent.mkdir(parents=True, exist_ok=True)
    write(p, callback)

# 2) Put the WARP/VPN switch into the main mode area.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeBar composable not found")
body = s[a:b]
ui_anchor = "    if-eqz v4, :cond_5"
ui_insert = """
    const-string v0, "WARP / VPN"
    const-string v1, "WARP — только WireGuard-профили"
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v2
    new-instance v3, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
    invoke-direct {v3}, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;-><init>()V
    const/4 v4, 0x0
    move-object v5, p5
    const/16 v6, 0x30
    const/16 v7, 0x10
    invoke-static/range {v0 .. v7}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V
"""
if "WarpModeToggleCallback" not in body:
    if body.count(ui_anchor) != 1:
        raise SystemExit("ModeBar UI insertion anchor changed")
    body = body.replace(ui_anchor, ui_anchor + ui_insert, 1)
    s = s[:a] + body + s[b:]
    write(p, s)

if "WarpModeToggleCallback" not in body:
    if ui_anchor not in body:
        raise SystemExit("ModeBar UI insertion anchor changed")
    body = body.replace(ui_anchor, ui_insert, 1)
    s = s[:a] + body + s[b:]
    write(p, s)

# 3) Aggregate every subscription, including the LOCAL bucket used by imported files.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
a = s.find(".method public static getAllSubscriptionServers()Ljava/util/List;")
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("getAllSubscriptionServers method missing")
body = s[a:b]
local_skip = """ invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v4
 if-nez v4, :scan_all_loop"""
if local_skip in body:
    body = body.replace(local_skip, """ invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v4
 # LOCAL contains manually imported config files and must be scanned too.""", 1)
if "WarpMode;->isWarpProfile" not in body:
    anchor = """ check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"""
    inject = """ check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v3
 invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpMode;->isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v4
 if-eqz v3, :scan_vpn_only
 if-eqz v4, :scan_all_servers_loop
 goto :scan_mode_match
 :scan_vpn_only
 if-eqz v4, :scan_mode_match
 goto :scan_all_servers_loop
 :scan_mode_match
 # Deduplicate by the serialized profile first, then raw URL, then stable ID.
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getOutboundJson()Ljava/lang/String;
 move-result-object v3
 if-eqz v3, :scan_key_raw
 invoke-virtual {v3}, Ljava/lang/String;->isEmpty()Z
 move-result v4
 if-eqz v4, :scan_key_ready
 :scan_key_raw
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getRawUrl()Ljava/lang/String;
 move-result-object v3
 if-eqz v3, :scan_key_id
 invoke-virtual {v3}, Ljava/lang/String;->isEmpty()Z
 move-result v4
 if-eqz v4, :scan_key_ready
 :scan_key_id
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 :scan_key_ready
 invoke-interface {v0, v3, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"""
    if anchor not in body:
        raise SystemExit("Aggregate profile filter/dedup anchor changed")
    body = body.replace(anchor, inject, 1)
s = s[:a] + body + s[b:]
# Local ping results must be persisted back into the local config bucket as well.
a = s.find(".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V")
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("updatePingsAllSubscriptions method missing")
body = s[a:b]
local_skip = """ invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v3
 if-nez v3, :update_all_ping_loop"""
if local_skip in body:
    body = body.replace(local_skip, """ invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v3
 # Persist ping results for LOCAL profiles imported from files too.""", 1)
s = s[:a] + body + s[b:]
write(p, s)

# 4) A selected WireGuard/WARP profile is persistent: watchdog failover must not auto-switch it.
p, s = read("com/vlessforu/vpn/service/VlessForUVpnService.smali")
sig = ".method public final declared-synchronized failover(Lcom/vlessforu/vpn/core/ServerProfile;Z)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("failover method missing")
body = s[a:b]
guard = """    :try_start_0
    sget-object v0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->_vpnState:Lkotlinx/coroutines/flow/StateFlowImpl;"""
guarded = """    :try_start_0
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpMode;->isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z
    move-result v0
    if-eqz v0, :warp_failover_allowed
    const/4 v0, 0x0
    iput-boolean v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->retryPending:Z
    monitor-exit p0
    return-void
    :warp_failover_allowed
    sget-object v0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->_vpnState:Lkotlinx/coroutines/flow/StateFlowImpl;"""
if "isActiveWarp" not in body:
    if guard not in body:
        raise SystemExit("failover guard insertion anchor changed")
    body = body.replace(guard, guarded, 1)
    s = s[:a] + body + s[b:]
    write(p, s)

# 5) Recreate the core + TUN automatically after three failed reconnect attempts.
p, s = read("com/vlessforu/vpn/service/VlessForUVpnService.smali")
field = ".field public volatile autoRecoveryCount:I"
if field not in s:
    anchor = ".field public volatile retryPending:Z"
    if anchor not in s:
        raise SystemExit("VPN service retryPending field missing")
    s = s.replace(anchor, anchor + "\n" + field, 1)
sig = ".method public final wakeUp(Ljava/lang/String;)V"
a = s.find(sig)
b = s.find(".end method", a)
body = s[a:b]
retry_anchor = """    if-nez v0, :cond_5

    .line 61
    sget-object v0, Lcom/vlessforu/vpn/diagnostics/AppLog;->buffer:Lkotlin/collections/ArrayDeque;"""
retry_insert = """    if-nez v0, :cond_5

    iget v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I
    add-int/lit8 v0, v0, 0x1
    iput v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I
    const/4 v1, 0x3
    if-lt v0, v1, :auto_recovery_reset_done
    const/4 v0, 0x0
    iput v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I
    iget-object v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->tunnelLock:Ljava/lang/Object;
    monitor-enter v0
    invoke-virtual {p0}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->teardownLocked()V
    monitor-exit v0
    :auto_recovery_reset_done

    .line 61
    sget-object v0, Lcom/vlessforu/vpn/diagnostics/AppLog;->buffer:Lkotlin/collections/ArrayDeque;"""
if "auto_recovery_reset_done" not in body:
    if retry_anchor not in body:
        raise SystemExit("wakeUp retry insertion anchor changed")
    body = body.replace(retry_anchor, retry_insert, 1)
    s = s[:a] + body + s[b:]
# Reset escalation counter only after a real connection succeeds.
sig = ".method public final onConnected(Lcom/vlessforu/vpn/core/TunnelPlan;Z)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("onConnected method missing")
body = s[a:b]
if "autoRecoveryCount:I" not in body:
    anchor = ".locals "
    pos = body.find(anchor)
    if pos < 0:
        raise SystemExit("onConnected locals declaration missing")
    eol = body.find("\n", pos)
    body = body[:eol+1] + "    const/4 v0, 0x0\n    iput v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I\n\n" + body[eol+1:]
    s = s[:a] + body + s[b:]
write(p, s)

print("WARP/VPN mode added; local file imports included and deduplicated; WARP failover suppressed; automatic core/TUN reset added after three failed retries.")
