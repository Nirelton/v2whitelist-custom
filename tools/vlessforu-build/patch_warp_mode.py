#!/usr/bin/env python3
"""Add an explicit WARP/VPN scan target, include local file imports, and harden recovery."""
from pathlib import Path
import re, sys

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
retry_anchor = "    if-nez v0, :cond_5"
retry_insert = """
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
"""
if "auto_recovery_reset_done" not in body:
    if body.count(retry_anchor) != 1:
        raise SystemExit("wakeUp retry insertion anchor changed")
    body = body.replace(retry_anchor, retry_anchor + retry_insert, 1)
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


# --- 3.0.1 hardening: compact main-screen switch, canonical dedupe, mode-safe pool ---
def replace_method_exact(source, signature, replacement):
    a = source.find(signature)
    if a < 0:
        raise SystemExit("Required method missing: " + signature)
    b = source.find(".end method", a)
    if b < 0:
        raise SystemExit("Method terminator missing: " + signature)
    b += len(".end method")
    return source[:a] + replacement + source[b:]

# WARP failover protection is active only while the explicit WARP mode is selected.
p, s = read("com/vlessforu/vpn/data/WarpMode.smali")
active = r""".method public static isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z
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
.end method"""
s = replace_method_exact(s, ".method public static isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z", active)
write(p, s)

# Profile helper: identify the active protocol and normalize outbound tags before deduplication.
warp_helper = r""".class public final Lcom/vlessforu/vpn/data/WarpProfile;
.super Ljava/lang/Object;
.method public static isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 .locals 1
 invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpMode;->isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v0
 return v0
.end method
.method public static key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 .locals 4
 # WARP imports are often duplicated with freshly generated profile IDs.
 # Use their full outbound config as identity; ordinary proxy nodes retain IDs.
 invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v0
 if-eqz v0, :warp_key_original_id
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getOutboundJson()Ljava/lang/String;
 move-result-object v1
 if-eqz v1, :warp_key_fallback
 invoke-virtual {v1}, Ljava/lang/String;->isEmpty()Z
 move-result v2
 if-nez v2, :warp_key_fallback
 const-string v2, "__warp_config__:"
 invoke-virtual {v2, v1}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v0
 return-object v0
 :warp_key_fallback
 new-instance v0, Ljava/lang/StringBuilder;
 const-string v1, "__warp_config__:"
 invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getProtocol()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getAddress()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getPort()I
 move-result v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getUuid()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getPublicKey()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getShortId()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v0
 return-object v0
 :warp_key_original_id
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v0
 return-object v0
.end method
.method public static filterForCurrentMode(Ljava/util/List;)Ljava/util/List;
 .locals 5
 new-instance v0, Ljava/util/ArrayList;
 invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v1
 invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :warp_filter_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :warp_filter_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v3}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v4
 if-ne v4, v1, :warp_filter_loop
 invoke-virtual {v0, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
 goto :warp_filter_loop
 :warp_filter_done
 return-object v0
.end method
.method public static mapPings(Ljava/util/Map;Ljava/util/List;Ljava/util/List;)Ljava/util/Map;
 .locals 6
 new-instance v0, Ljava/util/HashMap;
 invoke-direct {v0}, Ljava/util/HashMap;-><init>()V
 invoke-interface {p2}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :warp_ping_build
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :warp_ping_apply_start
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-virtual {v2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 invoke-interface {p0, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
 move-result-object v4
 if-eqz v4, :warp_ping_build
 invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3, v4}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :warp_ping_build
 :warp_ping_apply_start
 new-instance v5, Ljava/util/HashMap;
 invoke-direct {v5}, Ljava/util/HashMap;-><init>()V
 invoke-interface {p1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :warp_ping_apply
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :warp_ping_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
 move-result-object v4
 if-eqz v4, :warp_ping_apply
 invoke-virtual {v2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 invoke-interface {v5, v3, v4}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :warp_ping_apply
 :warp_ping_done
 return-object v5
.end method
.method public static poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 .locals 3
 invoke-static {p1}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v0
 if-eqz v0, :warp_pool_source_scoped
 const-string v0, "__pool__warp:"
 invoke-static {p1}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v0
 return-object v0
 :warp_pool_source_scoped
 new-instance v0, Ljava/lang/StringBuilder;
 const-string v1, "__pool__:"
 invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
 invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 const-string v1, ":"
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v0
 invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v0
 return-object v0
.end method
.method public static copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
 .locals 31
 move-object/from16 v0, p0
 move-object/from16 v1, p1
 const/4 v2, 0x0
 const/4 v3, 0x0
 const/4 v4, 0x0
 const/4 v5, 0x0
 const/4 v6, 0x0
 const/4 v7, 0x0
 const/4 v8, 0x0
 const/4 v9, 0x0
 const/4 v10, 0x0
 const/4 v11, 0x0
 const/4 v12, 0x0
 const/4 v13, 0x0
 const/4 v14, 0x0
 const/4 v15, 0x0
 const/16 v16, 0x0
 const/16 v17, 0x0
 const/16 v18, 0x0
 const/16 v19, 0x0
 const/16 v20, 0x0
 const/16 v21, 0x0
 const-wide/16 v22, 0x0
 const-wide/16 v24, 0x0
 const/16 v26, 0x0
 const/16 v27, 0x0
 const/16 v28, 0x0
 const v29, 0x3fffffe
 const/16 v30, 0x0
 invoke-static/range {v0 .. v30}, Lcom/vlessforu/vpn/core/ServerProfile;->copy$default(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;ILjava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;JJLjava/lang/String;Ljava/lang/String;Ljava/lang/String;ILjava/lang/Object;)Lcom/vlessforu/vpn/core/ServerProfile;
 move-result-object v0
 return-object v0
.end method
.method public static mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;
 .locals 5
 new-instance v0, Ljava/util/HashMap;
 invoke-direct {v0}, Ljava/util/HashMap;-><init>()V
 invoke-interface {p1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :warp_ping_map_sub_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :warp_ping_map_sub_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {p2, v2}, Lcom/vlessforu/vpn/data/WarpProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v3
 invoke-interface {p0, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
 move-result-object v4
 if-eqz v4, :warp_ping_map_sub_loop
 invoke-virtual {v2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3, v4}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :warp_ping_map_sub_loop
 :warp_ping_map_sub_done
 return-object v0
.end method
.method public static bestForAutoSelect()Lcom/vlessforu/vpn/core/ServerProfile;
 .locals 12
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getUsable()Ljava/util/List;
 move-result-object v0
 if-eqz v0, :warp_auto_none
 invoke-interface {v0}, Ljava/util/List;->isEmpty()Z
 move-result v1
 if-nez v1, :warp_auto_none
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 const/4 v2, 0x0
 const-wide v3, 0x7fffffffffffffffL
 const-wide/16 v9, 0x0
 :warp_auto_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v5
 if-eqz v5, :warp_auto_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v6
 check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 if-nez v2, :warp_auto_check_ping
 move-object v2, v6
 :warp_auto_check_ping
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getPing()J
 move-result-wide v7
 cmp-long v11, v7, v9
 if-lez v11, :warp_auto_loop
 cmp-long v11, v7, v3
 if-gez v11, :warp_auto_loop
 move-wide v3, v7
 move-object v2, v6
 goto :warp_auto_loop
 :warp_auto_done
 return-object v2
 :warp_auto_none
 const/4 v0, 0x0
 return-object v0
.end method
"""
p = smali / "com/vlessforu/vpn/data/WarpProfile.smali"
p.parent.mkdir(parents=True, exist_ok=True)
write(p, warp_helper)
if "__warp_config__:" not in warp_helper or '"__pool__warp:"' not in warp_helper:
    raise SystemExit("Canonical WARP identity/deduplication helpers are missing")

# Replace the aggregate pool: include LOCAL/file imports, filter by mode, dedupe canonical configs.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
get_all = r""".method public static getAllSubscriptionServers()Ljava/util/List;
 .locals 14
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
 move-result-object v1
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v8
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :warp_all_subs
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :warp_all_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v4
 if-eqz v4, :warp_all_subs
 # Emit one diagnostic per source before merging: this reveals omissions before the scanner.
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v10
 invoke-interface {v4}, Ljava/util/List;->size()I
 move-result v11
 new-instance v12, Ljava/lang/StringBuilder;
 const-string v13, "source="
 invoke-direct {v12, v13}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
 invoke-virtual {v12, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v12
 const-string v13, " loaded="
 invoke-virtual {v12, v13}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v12
 invoke-virtual {v12, v11}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
 move-result-object v12
 invoke-virtual {v12}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v13
 const-string v12, "VFU-POOL"
 invoke-static {v12, v13}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
 invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v5
 :warp_all_servers
 invoke-interface {v5}, Ljava/util/Iterator;->hasNext()Z
 move-result v6
 if-eqz v6, :warp_all_subs
 invoke-interface {v5}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v6
 check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v7
 if-ne v7, v8, :warp_all_servers
 invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/WarpProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v7
 invoke-interface {v0, v7}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
 move-result v9
 if-nez v9, :warp_all_servers
 invoke-static {v6, v7}, Lcom/vlessforu/vpn/data/WarpProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
 move-result-object v6
 invoke-interface {v0, v7, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :warp_all_servers
 :warp_all_done
 new-instance v1, Ljava/util/ArrayList;
 invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
 move-result-object v2
 invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
 invoke-interface {v1}, Ljava/util/List;->size()I
 move-result v10
 new-instance v12, Ljava/lang/StringBuilder;
 const-string v13, "TOTAL="
 invoke-direct {v12, v13}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
 invoke-virtual {v12, v10}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
 move-result-object v12
 invoke-virtual {v12}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v13
 const-string v12, "VFU-POOL"
 invoke-static {v12, v13}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
 return-object v1
.end method"""
s = replace_method_exact(s, ".method public static getAllSubscriptionServers()Ljava/util/List;", get_all)

source_subs = r""".method public static getAllSourceSubscriptions()Ljava/util/List;
 .locals 7
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v1
 invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v2
 invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v1
 invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v2
 invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v1
 check-cast v1, Ljava/util/List;
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :source_published_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :source_custom_start
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v4
 invoke-interface {v0, v4, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :source_published_loop
 :source_custom_start
 sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_custom:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v1
 check-cast v1, Ljava/util/List;
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :source_custom_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :source_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v4
 invoke-interface {v0, v4, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :source_custom_loop
 :source_done
 new-instance v1, Ljava/util/ArrayList;
 invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
 move-result-object v2
 invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
 return-object v1
.end method"""

rebuild = r""".method public static rebuildScanPool()V
 .locals 3
 invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
 move-result v0
 if-eqz v0, :warp_pool_active
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
 move-result-object v1
 goto :warp_pool_filter
 :warp_pool_active
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v1
 invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpProfile;->filterForCurrentMode(Ljava/util/List;)Ljava/util/List;
 move-result-object v1
 :warp_pool_filter
 sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
 const/4 v2, 0x0
 invoke-virtual {v0, v2, v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 return-void
.end method"""
s = replace_method_exact(s, ".method public static rebuildScanPool()V", rebuild)

update_all = r""".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V
 .locals 6
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
 move-result-object v0
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :warp_ping_all_subs
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :warp_ping_all_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v2}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v3
 if-eqz v3, :warp_ping_all_subs
 invoke-static {p0, v3, v2}, Lcom/vlessforu/vpn/data/WarpProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;
 move-result-object v4
 invoke-static {v4, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V
 goto :warp_ping_all_subs
 :warp_ping_all_done
 return-void
.end method"""
s = replace_method_exact(s, ".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V", update_all)
source_sig = ".method public static getAllSourceSubscriptions()Ljava/util/List;"
if source_sig in s:
    s = replace_method_exact(s, source_sig, source_subs)
else:
    s += "\n" + source_subs + "\n"
if s.count(source_sig) != 1:
    raise SystemExit("Definitive source list helper must exist exactly once")
if "if-eqz v4, :warp_all_subs" not in get_all:
    raise SystemExit("Null guard missing for empty/uninitialized subscription server list")
if get_all.count('"VFU-POOL"') != 2 or '"source="' not in get_all or '"TOTAL="' not in get_all:
    raise SystemExit("Per-source and total aggregate diagnostics are missing")
if "if-eqz v3, :warp_ping_all_subs" not in update_all:
    raise SystemExit("Null guard missing for per-subscription ping persistence")
write(p, s)

# The WARP switch is compact and sits immediately to the left of the blacklist/whitelist control.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
# Remove the earlier full-width switch insertion; the compact control below replaces it.
full_block = """    const-string v0, "WARP / VPN"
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
s = s.replace(full_block, "")
# Width branch only for the WARP title; every other SwitchRow keeps its original full-width behavior.
# Patch only the SwitchRow method; retain full width for every other settings row.
wa = s.find(".method public static final SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V")
wb = s.find(".end method", wa)
if wa < 0 or wb < 0:
    raise SystemExit("SwitchRow method missing")
switch_body = s[wa:wb]
# Keep original .locals count; the compact width branch uses only v0-v7.
if "warp_switch_full_width" not in switch_body:
    needle = "invoke-static {v6, v7}, Landroidx/compose/foundation/layout/SizeKt;->fillMaxWidth(Landroidx/compose/ui/Modifier;F)Landroidx/compose/ui/Modifier;"
    end_needle = "move-result-object v6"
    call_at = switch_body.find(needle)
    start_at = switch_body.rfind("const/high16 v7, 0x3f800000", 0, call_at)
    end_at = switch_body.find(end_needle, call_at)
    if call_at < 0 or start_at < 0 or end_at < 0:
        raise SystemExit("SwitchRow width anchor changed")
    end_at += len(end_needle)
    replacement = """const/high16 v7, 0x3f800000
    invoke-static {v6, v7}, Landroidx/compose/foundation/layout/SizeKt;->fillMaxWidth(Landroidx/compose/ui/Modifier;F)Landroidx/compose/ui/Modifier;
    move-result-object v6"""
    switch_body = switch_body[:start_at] + replacement + switch_body[end_at:]
    s = s[:wa] + switch_body + s[wb:]
write(p, s)

# Add a composable wrapper using the existing Material switch-row visual.
p = smali / "com/vlessforu/vpn/ui/WarpModeToggle.smali"
write(p, r""".class public final Lcom/vlessforu/vpn/ui/WarpModeToggle;
.super Ljava/lang/Object;
.method public static final Show(Landroidx/compose/runtime/GapComposer;I)V
 .locals 10
 const-string v2, "WARP / VPN"
 const-string v3, ""
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v4
 new-instance v5, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
 invoke-direct {v5}, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;-><init>()V
 const/4 v6, 0x1
 move-object v7, p0
 move v8, p1
 const/4 v9, 0x0
 invoke-static/range {v2 .. v9}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V
 return-void
.end method
""")
# Insert in both responsive layouts before the existing blacklist/whitelist toggle.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
mode_call = "    invoke-static {v5, p0, v7, p2, v4}, Lcom/vlessforu/vpn/ui/components/ServerCardKt;->ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
mode_replacement = """    invoke-static {p2, v4}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V
    sget-object v7, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
""" + mode_call
if "WarpModeToggle;->Show" not in s:
    if s.count(mode_call) != 2:
        raise SystemExit("ModeBar switch callsites changed; refusing to place WARP control")
    s = s.replace(mode_call, mode_replacement)
write(p, s)

# The wide layout previously used a Box, so WARP was overlaid with the whitelist switch.
# Give it the same horizontal Row policy as the narrow layout. Avoid matching .line directives:
# Apktool inserts variable amounts of line metadata and blank lines between these instructions.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
wide_call = "invoke-static {p3, v4}, Landroidx/compose/foundation/layout/BoxKt;->maybeCachedBoxMeasurePolicy("
box_at = s.find(wide_call)
if box_at < 0:
    raise SystemExit("Wide layout Box measure-policy call not found")
align_text = "sget-object p3, Landroidx/compose/ui/Alignment$Companion;->Center:Landroidx/compose/ui/BiasAlignment;"
align_at = s.rfind(align_text, 0, box_at)
result_text = "move-result-object p3"
result_at = s.find(result_text, box_at)
if align_at < 0 or result_at < 0:
    context_start = max(0, box_at - 500)
    raise SystemExit("Could not locate wide Box policy block:\n" + s[context_start:box_at + 500])
block_start = s.rfind("\n", 0, align_at) + 1
result_end = s.find("\n", result_at)
if result_end < 0:
    result_end = len(s)
wide_row = """    sget-object p3, Landroidx/compose/foundation/layout/OffsetKt;->Center:Landroidx/compose/foundation/layout/FlowRowOverflow;
    sget-object v8, Landroidx/compose/ui/Alignment$Companion;->CenterVertically:Landroidx/compose/ui/BiasAlignment$Vertical;
    const/16 v9, 0x36
    invoke-static {p3, v8, p2, v9}, Landroidx/compose/foundation/layout/RowKt;->rowMeasurePolicy(Landroidx/compose/foundation/layout/Arrangement$Horizontal;Landroidx/compose/ui/BiasAlignment$Vertical;Landroidx/compose/runtime/GapComposer;I)Landroidx/compose/foundation/layout/RowMeasurePolicy;
    move-result-object p3"""
if "rowMeasurePolicy" not in s[block_start:result_end]:
    s = s[:block_start] + wide_row + s[result_end:]
write(p, s)


# Reduce the original two-segment switch so both controls fit on the same row.
p, s = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeToggleSwitch method missing")
body = s[a:b]
if not any(width in body for width in ("0x430c0000", "0x43100000", "0x430c0000")):
    body, changed = re.subn(r"const/high16 v\d+, 0x43780000", "const/high16 v4, 0x43160000", body, count=1)
    if changed != 1:
        raise SystemExit("Could not locate original blacklist/whitelist switch width")
s = s[:a] + body + s[b:]
write(p, s)

for rel in (
    "com/vlessforu/vpn/ui/WarpModeToggle.smali",
    "com/vlessforu/vpn/ui/components/ModeBarKt.smali",
    "com/vlessforu/vpn/ui/components/ServerCardKt.smali",
):
    _, check_text = read(rel)
    if "PaddingKt;->padding-qDBjuR0" in check_text:
        raise SystemExit("Invalid PaddingKt method reference remains in " + rel)
    if "WarpModeToggle;->shiftLeft" in check_text or "WarpModeToggle;->shiftRight" in check_text:
        raise SystemExit("Invalid WARP spacing helper call remains in " + rel)
# WARP auto-select must keep the original sequential connection/fallback loop.
# The list passed into establishPrimary is already filtered by the WARP/VPN pool and country exclusions.
# ServerSelector's generic eligibility filter drops WARP profiles, so replace only its resulting
# candidate list in WARP mode while retaining the same retry loop for every candidate.
matches = list(root.glob("smali*/com/vlessforu/vpn/service/VlessForUVpnService$establishPrimary$2.smali"))
if not matches:
    raise SystemExit("establishPrimary coroutine not found for WARP auto-select patch")
service_file = matches[0]
service_text = service_file.read_text(encoding="utf-8")
method_sig = ".method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;"
method_start = service_text.find(method_sig)
method_end = service_text.find(".end method", method_start)
if method_start < 0 or method_end < 0:
    raise SystemExit("establishPrimary invokeSuspend method missing")
method_body = service_text[method_start:method_end]
if "warp_auto_candidates_ready" not in method_body:
    import re
    anchor = re.compile(r"(?m)^\s*:cond_0\n(?:[ \t]*\.line \d+\n)*[ \t]*move-object/from16 v15, v24\s*$")
    repl = """    :cond_0
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v1
    if-eqz v1, :warp_auto_candidates_ready
    move-object/from16 v1, p0
    iget-object v1, v1, Lcom/vlessforu/vpn/service/VlessForUVpnService$establishPrimary$2;->$servers:Ljava/util/List;
    new-instance v0, Ljava/util/ArrayList;
    invoke-direct {v0, v1}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    :warp_auto_candidates_ready
    move-object/from16 v15, v24"""
    method_body, n = anchor.subn(repl, method_body, count=1)
    if n != 1:
        raise SystemExit(f"establishPrimary candidate-list anchor mismatch (matches={n})")
    service_text = service_text[:method_start] + method_body + service_text[method_end:]
    service_file.write_text(service_text, encoding="utf-8")
else:
    if "WarpMode;->isEnabled()Z" not in method_body:
        raise SystemExit("WARP auto-select marker exists without mode guard")
if re.search(r"(?m)^\s*const/4 v(?:1[6-9]|2[0-9]|3[01]),", warp_helper):
    raise SystemExit("copyWithPoolId uses const/4 with an out-of-range 4-bit register")
print("WARP auto-select uses the complete mode-filtered pool and retains sequential fallback.")

# WARP profiles are pinned, not abandoned: retry the same profile without tearing its tunnel down.
p, s = read("com/vlessforu/vpn/service/VlessForUVpnService.smali")
fail_sig = ".method public final declared-synchronized failover(Lcom/vlessforu/vpn/core/ServerProfile;Z)V"
fa = s.find(fail_sig)
fb = s.find(".end method", fa)
if fa < 0 or fb < 0:
    raise SystemExit("failover method missing during WARP pinning finalization")
fbody = s[fa:fb]
guard_start = "    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpMode;->isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z"
if guard_start not in fbody or ":warp_failover_allowed" not in fbody:
    raise SystemExit("WARP failover guard missing; refusing to build an unpinned WARP mode")

# The three-attempt hard reset is for ordinary VPN only. WARP retries stay on the
# same active WireGuard profile, preserving its selection and live VpnService.
wa = s.find(".method public final wakeUp(Ljava/lang/String;)V")
wb = s.find(".end method", wa)
if wa < 0 or wb < 0:
    raise SystemExit("wakeUp method missing during WARP recovery guard")
wbody = s[wa:wb]
lock_start = "    iget-object v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->tunnelLock:Ljava/lang/Object;"
if "WarpMode;->isActiveWarp" not in wbody and lock_start in wbody:
    wbody = wbody.replace(lock_start, """    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpMode;->isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z
    move-result v1
    if-nez v1, :auto_recovery_reset_done
    iget-object v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->tunnelLock:Ljava/lang/Object;""", 1)
    s = s[:wa] + wbody + s[wb:]
write(p, s)


# File-import duplicates can also exist inside a single LOCAL subscription.
# Normalize loadServers itself so the subscription editor, scanner and aggregate
# view all receive the same de-duplicated profile set.
p = smali / "com/vlessforu/vpn/data/WarpProfile.smali"
dedupe_method = r""".method public static dedupe(Ljava/util/List;)Ljava/util/List;
 .locals 6
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
 invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :warp_dedupe_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :warp_dedupe_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
 move-result v4
 if-nez v4, :warp_dedupe_loop
 invoke-interface {v0, v3, v2}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :warp_dedupe_loop
 :warp_dedupe_done
 new-instance v1, Ljava/util/ArrayList;
 invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
 move-result-object v2
 invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
 return-object v1
.end method"""
helper_text = p.read_text(encoding="utf-8")
if "dedupe(Ljava/util/List;)Ljava/util/List;" not in helper_text:
    p.write_text(helper_text + "\n" + dedupe_method, encoding="utf-8")

p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
load_sig = ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"
la = s.find(load_sig)
lb = s.find(".end method", la)
if la < 0 or lb < 0:
    raise SystemExit("loadServers method missing during local duplicate cleanup")
load_body = s[la:lb]
if "WarpProfile;->dedupe" not in load_body:
    import re
    nl = chr(10)
    returns = list(re.finditer(r"(?m)^([ \t]*)return-object (v\d+)$", load_body))
    if not returns:
        raise SystemExit("loadServers has no List return to normalize")
    for idx, match in reversed(list(enumerate(returns))):
        indent, reg = match.group(1), match.group(2)
        replacement = (
            indent + "if-eqz " + reg + ", :warp_dedupe_null_" + str(idx) + nl
            + indent + "invoke-static {" + reg + "}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;" + nl
            + indent + "move-result-object " + reg + nl
            + indent + ":warp_dedupe_null_" + str(idx) + nl
            + indent + "return-object " + reg
        )
        load_body = load_body[:match.start()] + replacement + load_body[match.end():]
    s = s[:la] + load_body + s[lb:]
    write(p, s)

# Persist the cleaned built-in list too (the local bucket is cleaned by the next ping flush).
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
load_sig = ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"
la = s.find(load_sig)
lb = s.find(".end method", la)
load_body = s[la:lb]
persist_call = "    invoke-static {v1, v0}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V"
persist_at = load_body.find(persist_call)
if persist_at < 0:
    raise SystemExit("Built-in persist callsite missing during dedupe persistence")
if "WarpProfile;->dedupe" not in load_body[max(0, persist_at - 180):persist_at]:
    persist_replacement = nl.join([
        "    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;",
        "    move-result-object v0",
        persist_call
    ])
    load_body = load_body.replace(persist_call, persist_replacement, 1)
    s = s[:la] + load_body + s[lb:]
    write(p, s)


# Some file imports store a WireGuard outbound JSON even when the display protocol
# label is generic. Detect those too, without classifying unrelated VLESS nodes.
p, s = read("com/vlessforu/vpn/data/WarpMode.smali")
is_warp = r""".method public static isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 .locals 3
 if-eqz p0, :not_warp_json
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getProtocol()Ljava/lang/String;
 move-result-object v0
 if-eqz v0, :check_warp_json
 const-string v1, "wireguard"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "amneziawg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "awg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "warp"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 :check_warp_json
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getOutboundJson()Ljava/lang/String;
 move-result-object v0
 if-eqz v0, :not_warp_json
 const-string v1, "wireguard"
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "amneziawg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "\"protocol\":\"warp\""
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 :not_warp_json
 const/4 v0, 0x0
 return v0
 :is_warp_json
 const/4 v0, 0x1
 return v0
.end method"""
s = replace_method_exact(s, ".method public static isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z", is_warp)
write(p, s)


# File importers sometimes expose a generic label while retaining a WireGuard outbound.
p, s = read("com/vlessforu/vpn/data/WarpMode.smali")
is_warp = r""".method public static isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 .locals 3
 if-eqz p0, :not_warp_json
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getProtocol()Ljava/lang/String;
 move-result-object v0
 if-eqz v0, :check_warp_json
 const-string v1, "wireguard"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "amneziawg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "awg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "warp"
 invoke-virtual {v0, v1}, Ljava/lang/String;->equalsIgnoreCase(Ljava/lang/String;)Z
 move-result v2
 if-nez v2, :is_warp_json
 :check_warp_json
 invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getOutboundJson()Ljava/lang/String;
 move-result-object v0
 if-eqz v0, :not_warp_json
 const-string v1, "wireguard"
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "amneziawg"
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 const-string v1, "\"protocol\":\"warp\""
 invoke-virtual {v0, v1}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v2
 if-nez v2, :is_warp_json
 :not_warp_json
 const/4 v0, 0x0
 return v0
 :is_warp_json
 const/4 v0, 0x1
 return v0
.end method"""
s = replace_method_exact(s, ".method public static isWarpProfile(Lcom/vlessforu/vpn/core/ServerProfile;)Z", is_warp)
write(p, s)


# Pin the tunnel only while the explicit WARP mode is selected.
p, s = read("com/vlessforu/vpn/data/WarpMode.smali")
is_active_warp = r""".method public static isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z
 .locals 2
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v0
 if-eqz v0, :not_active_warp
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
.end method"""
s = replace_method_exact(s, ".method public static isActiveWarp(Lcom/vlessforu/vpn/service/VlessForUVpnService;)Z", is_active_warp)
write(p, s)
