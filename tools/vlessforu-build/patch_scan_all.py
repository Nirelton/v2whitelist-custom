#!/usr/bin/env python3
"""Add persisted scan aggregation; diagnostic-safe base for phantom subscription work."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
smali = root / "smali"

def file(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def put(p, s):
    p.write_text(s, encoding="utf-8")

# A separate MMKV flag; the existing delegated-property entry is reused only as
# the non-null KProperty argument required by the delegate implementation.
p, s = file("com/vlessforu/vpn/data/Prefs.smali")
if "scanAllSubscriptions$delegate" not in s:
    anchor = ".field public static final sortServersByPing$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"
    if anchor not in s: raise SystemExit("Prefs field anchor changed")
    s = s.replace(anchor, anchor + "\n.field public static final scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;", 1)
    anchor = "    sput-object v0, Lcom/vlessforu/vpn/data/Prefs;->backgroundSubscriptionCheck$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"
    init = anchor + """
    new-instance v0, Lcom/vlessforu/vpn/data/Prefs$bool$1;
    const-string v2, "scan_all_subscriptions"
    const/4 v3, 0x1
    invoke-direct {v0, v2, v3}, Lcom/vlessforu/vpn/data/Prefs$bool$1;-><init>(Ljava/lang/String;Z)V
    sput-object v0, Lcom/vlessforu/vpn/data/Prefs;->scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;"""
    if anchor not in s: raise SystemExit("Prefs init anchor changed")
    put(p, s.replace(anchor, init, 1))

# Observable bridge: Compose observes this state; writes are persisted in MMKV.
p = smali / "com/vlessforu/vpn/data/ScanAllSubscriptions.smali"
p.parent.mkdir(parents=True, exist_ok=True)
put(p, """.class public final Lcom/vlessforu/vpn/data/ScanAllSubscriptions;
.super Ljava/lang/Object;
.field private static final enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
.method static constructor <clinit>()V
 .locals 4
 sget-object v0, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
 sget-object v1, Lcom/vlessforu/vpn/data/Prefs;->scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;
 sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
 const/4 v3, 0x3
 aget-object v2, v2, v3
 invoke-virtual {v1, v0, v2}, Lcom/vlessforu/vpn/data/Prefs$bool$1;->getValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;)Ljava/lang/Boolean;
 move-result-object v0
 invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 move-result-object v0
 sput-object v0, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 # Do not touch SubscriptionStore while this class is being initialized.
 return-void
.end method
.method public static isEnabled()Z
 .locals 1
 sget-object v0, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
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
 sget-object v1, Lcom/vlessforu/vpn/data/Prefs;->scanAllSubscriptions$delegate:Lcom/vlessforu/vpn/data/Prefs$bool$1;
 sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
 const/4 v3, 0x3
 aget-object v2, v2, v3
 invoke-virtual {v1, v0, v2, p0}, Lcom/vlessforu/vpn/data/Prefs$bool$1;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;Z)V
 invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
 move-result-object v0
 sget-object v1, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
 invoke-virtual {v1, v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
 # Pool rebuilding belongs to activate()/the explicit UI callback, never this setter.
 return-void
.end method
""")

# Compose switch callback.
p = smali / "com/vlessforu/vpn/ui/ScanAllSubscriptionsToggle.smali"
p.parent.mkdir(parents=True, exist_ok=True)
put(p, """.class public final Lcom/vlessforu/vpn/ui/ScanAllSubscriptionsToggle;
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
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 return-object v0
.end method
""")

# Temporary aggregate from all non-local subscriptions; persisted stores remain separate.
p, s = file("com/vlessforu/vpn/data/ServerRepository.smali")

if "getAllSubscriptionServers()Ljava/util/List;" not in s:
    method = """
.method public static getAllSubscriptionServers()Ljava/util/List;
 .locals 7
 # Use a LinkedHashMap keyed by ServerProfile.id. Different subscriptions can
 # contain the same profile ID; exposing duplicates crashes Compose LazyColumn.
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
 sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v1
 check-cast v1, Ljava/util/List;
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :scan_all_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :scan_all_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v4
 if-nez v4, :scan_all_loop
 invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v4
 invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v5
 :scan_all_servers_loop
 invoke-interface {v5}, Ljava/util/Iterator;->hasNext()Z
 move-result v6
 if-eqz v6, :scan_all_loop
 invoke-interface {v5}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v6
 check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v3
 invoke-interface {v0, v3, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :scan_all_servers_loop
 :scan_all_done
 new-instance v1, Ljava/util/ArrayList;
 invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
 move-result-object v2
 invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
 return-object v1
.end method
"""
    s += chr(10) + method

# This method is deliberately installed independently of getAllSubscriptionServers().
# The previous patch accidentally reused a Prefs insertion anchor here, so the call
# sites were emitted but this method was silently omitted from the repository class.
if "rebuildScanPool()V" not in s:
    pool_method = """
.method public static rebuildScanPool()V
 .locals 3
 invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
 move-result v0
 if-eqz v0, :scan_pool_active
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
 move-result-object v1
 goto :scan_pool_apply
 :scan_pool_active
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v0
 invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v1
 :scan_pool_apply
 sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
 const/4 v2, 0x0
 invoke-virtual {v0, v2, v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 return-void
.end method
"""
    s += chr(10) + pool_method

if "getAllSubscriptionServers()Ljava/util/List;" not in s or "rebuildScanPool()V" not in s:
    raise SystemExit("Shared-pool repository methods failed post-insertion validation")
put(p, s)

# Generalize the existing, proven ping-copy/persist routine for an arbitrary subscription.
if "updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V" not in s:
    a0 = s.find(".method public static updatePings(Ljava/util/Map;Z)V")
    b0 = s.find(".end method", a0)
    if a0 < 0 or b0 < 0: raise SystemExit("updatePings method not found")
    c = s[a0:b0 + len(".end method")]
    c = c.replace(".method public static updatePings(Ljava/util/Map;Z)V",
        ".method public static updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V", 1)
    c = c.replace("invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent()Ljava/util/List;",
        "invoke-static/range {p1 .. p1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;")
    c = c.replace("if-eqz p1, :cond_4", "nop")
    c = re.sub(r"invoke-static \{\}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive\(\)Lcom/vlessforu/vpn/data/Subscription;\n(?:\s*\.line \d+\n)*\s*move-result-object v2",
        "move-object/from16 v2, p1", c)
    if c.count("loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;") != 2:
        raise SystemExit("Per-subscription ping updater clone validation failed")
    # Keep non-active subscription scans from replacing the active UI StateFlow.
    tail_start = c.find("    :cond_3")
    tail_end = c.find("    :cond_4", tail_start)
    if tail_start < 0 or tail_end < 0:
        raise SystemExit("Per-subscription ping updater tail changed")
    c = c[:tail_start] + """    :cond_3
    move-object v0, v2
    move-object/from16 v2, p1
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V

    :cond_4""" + c[tail_end + len("    :cond_4"):]
    s += "\n" + c

if "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in s:
    s += """
.method public static updatePingsAllSubscriptions(Ljava/util/Map;)V
 .locals 4
 sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v0
 check-cast v0, Ljava/util/List;
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :update_all_ping_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :update_all_ping_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v3
 if-nez v3, :update_all_ping_loop
 invoke-static {p0, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V
 goto :update_all_ping_loop
 :update_all_ping_done
 return-void
.end method
"""

# Only persist all-subscription results when updatePings is called with persist=true and the switch is ON.
a = s.find(".method public static updatePings(Ljava/util/Map;Z)V")
b = s.find(".end method", a)
body = s[a:b]
if "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in body:
    anchor = "    :cond_4\n    monitor-exit v1"
    inject = """    :cond_4
    if-eqz p1, :skip_scan_all_persist
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :skip_scan_all_persist
    invoke-static/range {p0 .. p0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :skip_scan_all_persist
    monitor-exit v1"""
    if anchor not in body: raise SystemExit("updatePings persistence tail changed")
    body = body.replace(anchor, inject, 1)
    s = s[:a] + body + s[b:]
# Prevent the synthetic all-subscriptions pool from being persisted as the active real subscription.
a = s.find(".method public static updatePings(Ljava/util/Map;Z)V")
b = s.find(".end method", a)
body = s[a:b]
persist_anchor = "    if-eqz p1, :cond_4"
persist_guard = persist_anchor + """
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v3
    if-nez v3, :cond_4"""
if "if-nez v3, :cond_4" not in body:
    if a < 0 or b < 0 or body.count(persist_anchor) != 1:
        raise SystemExit("Active subscription persistence branch changed")
    body = body.replace(persist_anchor, persist_guard, 1)
    s = s[:a] + body + s[b:]
put(p, s)

# The native probe semaphore is shared by DNS and URL checks. Twelve permits
# provide a moderate 4G-friendly increase over the stock six without opening
# the floodgate to dozens of simultaneous sockets on mobile networks.
p, tester = file("com/vlessforu/vpn/servers/ServerTester.smali")
ta = tester.find(".method static constructor <clinit>()V")
tb = tester.find(".end method", ta)
if ta < 0 or tb < 0:
    raise SystemExit("ServerTester static initializer missing")
tbody = tester[ta:tb]
if "const/16 v1, 0xc" not in tbody:
    if tbody.count("const/4 v1, 0x6") != 1:
        raise SystemExit("Native probe concurrency anchor changed")
    tbody = tbody.replace("const/4 v1, 0x6", "const/16 v1, 0xc", 1)
    tester = tester[:ta] + tbody + tester[tb:]
    put(p, tester)
if "const/16 v1, 0xc" not in tester[ta:tester.find(".end method", ta)]:
    raise SystemExit("Native probe concurrency was not raised to 12")

# Alter only the list passed into the existing scan coordinator.
p, s = file("com/vlessforu/vpn/ui/MainViewModel.smali")
a = s.find(".method public final testPingAll()V")
b = s.find(".end method", a)
body = s[a:b]
# _servers is a derived cache. Rebuild it on every scan request; the repository
# itself chooses either the active subscription or the full aggregate. This avoids
# any stale built-in-only list surviving a mode toggle or a missed StateFlow update.
if "scan_all_pool_rebuilt" not in body:
    locals_line = next((line for line in body.splitlines() if line.strip().startswith(".locals ")), None)
    if not locals_line:
        raise SystemExit("testPingAll locals declaration missing")
    pool_refresh = """    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    :scan_all_pool_rebuilt"""
    body = body.replace(locals_line, locals_line + "\n" + pool_refresh, 1)
if "scan_all_input_ready" not in body:
    anchor = "    check-cast v0, Ljava/util/List;\n\n    .line 10"
    inject = """    check-cast v0, Ljava/util/List;
    :scan_all_input_ready
    .line 10"""
    if anchor not in body: raise SystemExit("testPingAll insertion anchor changed")
    body = body.replace(anchor, inject, 1)
    s = s[:a] + body + s[b:]
# Fail closed if scan requests ever regress to using a stale _servers cache.
a = s.find(".method public final testPingAll()V")
b = s.find(".end method", a)
scan_body = s[a:b]
rebuild_line = "invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V"
if a < 0 or b < 0 or scan_body.count(rebuild_line) != 1:
    raise SystemExit("testPingAll must rebuild the repository pool exactly once")
if "if-eqz v1, :scan_all_pool_rebuilt" in scan_body:
    raise SystemExit("testPingAll still conditionally skips pool rebuild")
if scan_body.find(rebuild_line) > scan_body.find("MainViewModel;->servers"):
    raise SystemExit("testPingAll rebuild must happen before reading shared server StateFlow")
put(p, s)

# Keep the shared pool coherent when the active subscription or subscription set changes.
p, s = file("com/vlessforu/vpn/data/ServerRepository.smali")
a = s.find(".method public static activate(Ljava/lang/String;)V")
b = s.find(".end method", a)
body = s[a:b]
if "rebuildScanPool()V" not in body:
    marker = "    monitor-exit v0"
    if marker not in body: raise SystemExit("activate tail changed")
    body = body.replace(marker, "    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V\n\n" + marker, 1)
    s = s[:a] + body + s[b:]
put(p, s)

p, s = file("com/vlessforu/vpn/data/SubscriptionStore.smali")
a = s.find(".method public static publish()V")
b = s.find(".end method", a)
body = s[a:b]
if "rebuildScanPool()V" not in body:
    marker = "    return-void"
    inject = """    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v3
    if-eqz v3, :publish_pool_done
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    :publish_pool_done
    return-void"""
    if marker not in body: raise SystemExit("SubscriptionStore.publish tail changed")
    body = body.replace(marker, inject, 1)
    s = s[:a] + body + s[b:]
put(p, s)

print("Scan-all integration patched; scanner internals and WARP untouched.")
