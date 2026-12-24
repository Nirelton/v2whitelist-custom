#!/usr/bin/env python3
"""Make __all_servers__ a first-class virtual Subscription across store, repository, scanner and filters."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def find_smali(rel):
    # Apktool emits classes.dex into smali/ and secondary dex files into smali_classesN/.
    # Iterate those immediate directories explicitly; this mirrors the successful
    # lookup path used by the earlier repository patchers.
    search_roots = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
    matches = [d / rel for d in search_roots if (d / rel).is_file()]
    if len(matches) != 1:
        recursive = [p for p in root.rglob("*.smali") if p.as_posix().endswith("/" + rel)]
        raise SystemExit(
            "Expected exactly one " + rel +
            "; dex_dirs=" + repr([str(p) for p in search_roots]) +
            "; matches=" + repr([str(p) for p in matches]) +
            "; recursive=" + repr([str(p) for p in recursive])
        )
    return matches[0]

def read(rel):
    p = find_smali(rel)
    return p, p.read_text(encoding="utf-8")

def write(p, data):
    p.write_text(data, encoding="utf-8")

def region(src, sig):
    a = src.find(sig)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + sig)
    return a, b, src[a:b]

def replace_region(src, a, b, body):
    return src[:a] + body + src[b:]

# A) Factory for a real virtual Subscription object. It is not stored in _custom,
# but getActive()/loadServers() can use it exactly like a real source.
p, s = read("com/vlessforu/vpn/data/PhantomSubscription.smali")
factory_sig = ".method public static create()Lcom/vlessforu/vpn/data/Subscription;"
factory = r""".method public static create()Lcom/vlessforu/vpn/data/Subscription;
 .locals 11
 new-instance v0, Lcom/vlessforu/vpn/data/Subscription;
 const-string v1, "__all_servers__"
 const-string v2, "Все серверы"
 const-string v3, ""
 sget-object v4, Lcom/vlessforu/vpn/data/SubscriptionKind;->BUILTIN:Lcom/vlessforu/vpn/data/SubscriptionKind;
 const-wide/16 v5, 0x0
 const/4 v7, 0x0
 const/4 v8, 0x0
 const/4 v9, 0x0
 invoke-static {}, Ljava/util/Collections;->emptyList()Ljava/util/List;
 move-result-object v10
 invoke-direct/range {v0 .. v10}, Lcom/vlessforu/vpn/data/Subscription;-><init>(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lcom/vlessforu/vpn/data/SubscriptionKind;JILcom/vlessforu/vpn/happ/SubscriptionUserInfo;ZLjava/util/List;)V
 return-object v0
.end method"""
if factory_sig not in s:
    s += "\n" + factory + "\n"
if factory_sig not in s:
    raise SystemExit("Virtual subscription factory was not installed")
_, _, factory_body = region(s, factory_sig)
if "getAllSubscriptionServers()Ljava/util/List;" in factory_body:
    raise SystemExit("Virtual Subscription metadata factory must not rebuild the server pool")
write(p, s)

# B) SubscriptionStore.get("__all_servers__") returns the virtual Subscription
# while aggregate mode is active. getActive() naturally resolves the persisted ID.
p, s = read("com/vlessforu/vpn/data/SubscriptionStore.smali")
sig = ".method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;"
a, b, body = region(s, sig)
entry = """.method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    .locals 3
    const-string v0, "__all_servers__"
    invoke-virtual {p0, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :virtual_subscription_normal_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :virtual_subscription_normal_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/PhantomSubscription;->create()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    return-object v0
    :virtual_subscription_normal_lookup"""
if "virtual_subscription_normal_lookup" not in body:
    marker = ".method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;\n    .locals 3"
    if marker not in body:
        raise SystemExit("SubscriptionStore.get register layout changed")
    body = body.replace(marker, entry, 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")

# getActive() also resolves the virtual subscription directly from the scan mode.
# This covers app restart / publication races where the persisted activeId can
# briefly still be a real ID while scanAllSubscriptions is already true.
p, s = read("com/vlessforu/vpn/data/SubscriptionStore.smali")
sig = ".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;"
a, b, body = region(s, sig)
if "virtual_get_active_resolved" not in body:
    marker = ".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;\n    .locals 1"
    if marker not in body:
        raise SystemExit("SubscriptionStore.getActive register layout changed")
    body = body.replace(marker, ".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;\n    .locals 5", 1)
    body = body.replace(".locals 1", ".locals 5", 1)
    body = body.replace(".locals 5", """.locals 5
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :virtual_get_active_real
    const-string v0, "__all_servers__"
    sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v2
    invoke-virtual {v0, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-nez v2, :virtual_get_active_resolved
    # The persisted scan-mode flag is authoritative. Do not write Prefs here:
    # this obfuscated APK has no matching delegatedProperties field for that
    # synthetic property, and _activeId is only the in-memory selection mirror.
    sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    const/4 v2, 0x0
    invoke-virtual {v1, v2, v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    :virtual_get_active_resolved
    invoke-static {}, Lcom/vlessforu/vpn/data/PhantomSubscription;->create()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    return-object v0
    :virtual_get_active_real""", 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")

# C) setActive must persist the synthetic ID in Prefs and _activeId, not return
# after toggling a side flag. Background activation is ignored until user exits
# aggregate mode through the normal selector (which turns the flag off first).
p, s = read("com/vlessforu/vpn/data/SubscriptionStore.smali")
sig = ".method public static setActive(Ljava/lang/String;)V"
a, b, body = region(s, sig)

# The LOCAL tab uses ServerRepository._servers as its live list. Snapshot that
# list to the durable local subscription key before setActive changes activeId.
# This prevents switching to __all_servers__ from leaving only a stale
# localTunnelCount while the shared pool can no longer read the in-memory list.
local_snapshot = root / "smali/com/vlessforu/vpn/data/LocalSourceSnapshot.smali"
local_snapshot.parent.mkdir(parents=True, exist_ok=True)
local_snapshot.write_text(r""".class public final Lcom/vlessforu/vpn/data/LocalSourceSnapshot;
.super Ljava/lang/Object;

.method public static persistIfActive()V
    .locals 4
    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    const-string v2, "local"
    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :local_snapshot_done

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent()Ljava/util/List;
    move-result-object v1
    if-eqz v1, :local_snapshot_done
    invoke-interface {v1}, Ljava/util/List;->isEmpty()Z
    move-result v2
    if-nez v2, :local_snapshot_done

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v2
    invoke-static {v2, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V

    invoke-interface {v1}, Ljava/util/List;->size()I
    move-result v3
    new-instance v2, Ljava/lang/StringBuilder;
    const-string v0, "LOCAL_SNAPSHOT saved="
    invoke-direct {v2, v0}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2
    const/4 v0, 0x4
    const-string v3, "VFU-SCAN"
    const/4 v1, 0x0
    invoke-static {v0, v3, v2, v1}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V

    :local_snapshot_done
    return-void
.end method
""", encoding="utf-8")

snapshot_call = "    invoke-static {}, Lcom/vlessforu/vpn/data/LocalSourceSnapshot;->persistIfActive()V"
if snapshot_call not in body:
    method_header = sig + "\n    .locals 6"
    if method_header not in body:
        raise SystemExit("SubscriptionStore.setActive register declaration changed")
    body = body.replace(method_header, method_header + "\n" + snapshot_call, 1)

phantom_label = "    :phantom_all_servers_selected"
normal_label = "    :normal_subscription_selected"
phantom_at = body.find(phantom_label)
normal_at = body.find(normal_label, phantom_at + len(phantom_label)) if phantom_at >= 0 else -1
if phantom_at < 0:
    raise SystemExit("SubscriptionStore.setActive phantom label missing")
if normal_at < 0:
    raise SystemExit("SubscriptionStore.setActive normal-selection label missing")
phantom_branch = """    :phantom_all_servers_selected
    const/4 v1, 0x1
    invoke-static {v1}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
    const-string v0, "__all_servers__"
    # Persist only the scan-mode flag. The synthetic ID is an in-memory
    # selection mirror; never call a delegated-property setter on Symbol.
    sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    const/4 v2, 0x0
    invoke-virtual {v1, v2, v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    return-void
"""
normal_mode_guard = """    :normal_subscription_selected
    const/4 v1, 0x0
    invoke-static {v1}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
"""
body = body[:phantom_at] + phantom_branch + normal_mode_guard + body[normal_at + len(normal_label):]
if 'const-string v0, "__all_servers__"' not in body[phantom_at:phantom_at + len(phantom_branch)]:
    raise SystemExit("Virtual active-ID branch did not persist the sentinel ID")
if "kotlinx/coroutines/internal/Symbol;->setValue" in phantom_branch:
    raise SystemExit("Invalid Kotlin Symbol setter invocation in phantom activation")
if "StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z" not in phantom_branch:
    raise SystemExit("Phantom activation must update the in-memory active-ID StateFlow")
s = replace_region(s, a, b, body)
p.write_text(s, encoding="utf-8")

# D) loadServers(virtualSubscription) returns the whole aggregate, before normal
# BUILTIN logic can accidentally read Prefs.serversJson (the built-in cache).
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
sig = ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"
a, b, body = region(s, sig)
load_insert = """    const-string v0, "__all_servers__"
    invoke-virtual {p0, v0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    invoke-virtual {v0, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z"""
# Correct comparison uses the sentinel as receiver and the subscription ID as argument.
load_insert = """    const-string v0, "__all_servers__"
    invoke-virtual/range {p0 .. p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v0, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :virtual_subscription_load_normal
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :virtual_subscription_load_normal
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object v0
    return-object v0
    :virtual_subscription_load_normal"""
if "virtual_subscription_load_normal" not in body:
    marker = ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;\n    .locals 40"
    if marker not in body:
        raise SystemExit("ServerRepository.loadServers register layout changed")
    body = body.replace(marker, marker + "\n" + load_insert, 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")

# E) The MainViewModel selector must enter the repository through activate(),
# not merely set a boolean. activate() updates _activeId, _servers and country exclusions.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
old = """    const/4 v7, 0x1
    invoke-static {v7}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V"""
new = """    const-string v7, "__all_servers__"
    invoke-static {v7}, Lcom/vlessforu/vpn/data/ServerRepository;->activate(Ljava/lang/String;)V"""
if s.count(old) != 1:
    raise SystemExit("MainViewModel all-servers click path was not unique; found " + str(s.count(old)))
s = s.replace(old, new, 1)
write(p, s)

# F) Country filter updates the live repository state whenever virtual mode is
# active, even if a stale real activeId is observed during a concurrent publish.
p, s = read("com/vlessforu/vpn/ui/MainActivityKt$MainScreen$3$1$3$43$1.smali")
# Force the MMKV key to the virtual subscription ID while aggregate mode is active.
country_key_anchor = """    :pswitch_1
    check-cast p1, Ljava/lang/String;
"""
country_key_patch = country_key_anchor + """    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :phantom_country_filter_key_ready
    const-string p1, "__all_servers__"
    :phantom_country_filter_key_ready
"""
if "phantom_country_filter_key_ready" not in s:
    if s.count(country_key_anchor) != 1:
        raise SystemExit("Country filter subscription-key entry anchor changed")
    s = s.replace(country_key_anchor, country_key_patch, 1)

country_guard = """    :goto_4
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-nez v0, :phantom_country_filter_active
"""
country_label = """    :phantom_country_filter_active
    sget-object p0, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;"""
if "phantom_country_filter_active" not in s:
    anchor1 = """    :goto_4
    sget-object p0, Lcom/vlessforu/vpn/data/SubscriptionStore;->activeId:Lkotlinx/coroutines/flow/ReadonlyStateFlow;"""
    if s.count(anchor1) != 1:
        raise SystemExit("Country filter active-ID comparison anchor changed")
    s = s.replace(anchor1, country_guard + anchor1[len("    :goto_4\n"):], 1)
    anchor2 = """    sget-object p0, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;"""
    if s.count(anchor2) != 1:
        raise SystemExit("Country filter live-state update anchor changed")
    s = s.replace(anchor2, country_label, 1)
write(p, s)

# The aggregate list is already loaded by loadServers(virtualSubscription) above.
# Do not rebuild it a second time while holding writeLock. Release the lock first;
# then rebuild only for ordinary subscriptions, where WARP mode still needs filtering.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
sig = ".method public static activate(Ljava/lang/String;)V"
a, b, body = region(s, sig)
# The virtual-path goto skips the original loadServers block, where v2 is
# normally initialized to null for StateFlow.updateState(). Initialize it in
# the method prologue so every control-flow path has a verifier-safe reference.
if "activate_v2_null_initialized" not in body:
    marker = ".method public static activate(Ljava/lang/String;)V\n    .locals 4"
    if marker not in body:
        raise SystemExit("ServerRepository.activate register declaration changed")
    body = body.replace(
        marker,
        marker + "\n    const/4 v2, 0x0\n    # activate_v2_null_initialized",
        1
    )
init_at = body.find("const/4 v2, 0x0")
virtual_goto_at = body.find("goto :virtual_activation_servers_ready")
if init_at < 0 or (virtual_goto_at >= 0 and init_at > virtual_goto_at):
    raise SystemExit("activate() does not initialize v2 before the virtual-path branch")
# The final rebuild below owns _servers for ordinary subscriptions; enabling
# aggregate mode has already rebuilt it in setEnabled(true). Skip the original
# eager load in both cases so activation decodes the pool exactly once.
set_active_call = "    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->setActive(Ljava/lang/String;)V"
if "virtual_activation_servers_ready" not in body:
    if body.count(set_active_call) != 1:
        raise SystemExit("ServerRepository.activate setActive anchor changed")
    body = body.replace(set_active_call, set_active_call + """
    goto :virtual_activation_servers_ready""", 1)
    country_anchor = "    sget-object p0, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;"
    if body.count(country_anchor) != 1:
        raise SystemExit("ServerRepository.activate country-state anchor changed")
    body = body.replace(country_anchor, "    :virtual_activation_servers_ready\n" + country_anchor, 1)
rebuild_call = "    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V"
if "goto :virtual_activation_servers_ready" not in body:
    raise SystemExit("Repository activation still performs an eager duplicate loadServers pass")
if "virtual_activation_pool_rebuilt" not in body:
    if body.count(rebuild_call) != 1 or body.count("    monitor-exit v0") < 2:
        raise SystemExit("ServerRepository.activate rebuild/monitor layout changed")
    body = body.replace(
        rebuild_call + "\n\n    monitor-exit v0",
        # Release writeLock first, then rebuild for BOTH real and phantom modes.
        # The previous conditional skipped this call in aggregate mode and left
        # _servers pointing at the built-in source only.
        "    monitor-exit v0\n" +
        rebuild_call + "\n" +
        "    :virtual_activation_pool_rebuilt",
        1
    )
    s = replace_region(s, a, b, body)
    write(p, s)
_, _, activate_body = region(read("com/vlessforu/vpn/data/ServerRepository.smali")[1], sig)
if activate_body.find("const/4 v2, 0x0") > activate_body.find("goto :virtual_activation_servers_ready"):
    raise SystemExit("activate() verifier guard: v2 null is not initialized before branch")
if "activate_v2_null_initialized" not in activate_body:
    raise SystemExit("activate() verifier guard marker missing")
if "virtual_activation_pool_rebuilt" not in activate_body:
    raise SystemExit("Activation does not publish a freshly rebuilt scan pool")
release_at = activate_body.find("    monitor-exit v0")
rebuild_at = activate_body.find(rebuild_call)
if release_at < 0 or rebuild_at < 0 or rebuild_at < release_at:
    raise SystemExit("Activation rebuild must happen after releasing writeLock")
if "virtual_activate_pool_ready" in activate_body:
    raise SystemExit("Aggregate activation still contains the branch that skipped pool rebuilding")

# Static invariants: virtual selection must be a repository activation, must
# persist and resolve the sentinel, and must load the aggregate instead of builtin.
sub = read("com/vlessforu/vpn/data/SubscriptionStore.smali")[1]
_, _, get_body = region(sub, ".method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;")
_, _, set_body = region(sub, ".method public static setActive(Ljava/lang/String;)V")
if "PhantomSubscription;->create()Lcom/vlessforu/vpn/data/Subscription;" not in get_body:
    raise SystemExit("SubscriptionStore.get cannot resolve the virtual all-servers source")
_, _, active_body = region(sub, ".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;")
if "virtual_get_active_resolved" not in active_body or "SubscriptionStore;->_activeId" not in active_body:
    raise SystemExit("SubscriptionStore.getActive does not synchronize the virtual ID on process restart")
if "Prefs;->$delegatedProperties" in active_body or "Prefs;->activeSubscriptionId$delegate" in active_body:
    raise SystemExit("SubscriptionStore.getActive contains an invalid synthetic Prefs delegate reference")
if "Prefs;->$delegatedProperties" in active_body:
    raise SystemExit("SubscriptionStore.getActive must not modify Prefs from its getter")
if "PhantomSubscription;->create()Lcom/vlessforu/vpn/data/Subscription;" not in active_body:
    raise SystemExit("SubscriptionStore.getActive does not resolve the aggregate mode after restart")
if "LocalSourceSnapshot;->persistIfActive()V" not in set_body:
    raise SystemExit("Local tunnel snapshot is not called before active source changes")
snapshot_text = (root / "smali/com/vlessforu/vpn/data/LocalSourceSnapshot.smali").read_text(encoding="utf-8")
for token in (
    'const-string v2, "local"',
    "ServerRepository;->getCurrent()Ljava/util/List;",
    "ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;",
    "ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V",
    "LOCAL_SNAPSHOT saved=",
):
    if token not in snapshot_text:
        raise SystemExit("Local tunnel snapshot invariant missing: " + token)
branch_at = set_body.find(":phantom_all_servers_selected")
normal_at = set_body.find(":normal_subscription_selected", branch_at + 1)
if branch_at < 0 or normal_at < 0:
    raise SystemExit("setActive virtual branch boundaries are missing")
# The patcher itself owns this exact generated block. Comparing its source text
# avoids slicing into neighbouring original code when Apktool inserts metadata.
if phantom_branch.strip() not in set_body:
    raise SystemExit("Generated phantom active-ID block was not installed exactly")
if normal_mode_guard.strip() not in set_body:
    raise SystemExit("Selecting a real subscription does not disable aggregate mode")
if 'const-string v0, "builtin"' in phantom_branch:
    raise SystemExit("Phantom active-ID generator aliases the built-in subscription")

repo_text = read("com/vlessforu/vpn/data/ServerRepository.smali")[1]
_, _, load_body = region(repo_text, ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;")
if "getAllSubscriptionServers()Ljava/util/List;" not in load_body or "virtual_subscription_load_normal" not in load_body:
    raise SystemExit("Virtual loadServers path is missing")
if "invoke-virtual/range {p0 .. p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;" not in load_body:
    raise SystemExit("Virtual loadServers entry uses an invalid high-register 35c invocation")

selector = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")[1]
if "ServerRepository;->activate(Ljava/lang/String;)V" not in selector:
    raise SystemExit("All-servers selector still bypasses Repository.activate()")

country = read("com/vlessforu/vpn/ui/MainActivityKt$MainScreen$3$1$3$43$1.smali")[1]
if "phantom_country_filter_active" not in country:
    raise SystemExit("Country filter does not update in virtual subscription mode")
if 'const-string p1, "__all_servers__"' not in country or "phantom_country_filter_key_ready" not in country:
    raise SystemExit("Country filter does not persist exclusions under the virtual subscription ID")

print("Virtual all-servers source is now first-class: active ID persists/resolves, loadServers returns aggregate, selector activates repository and country exclusions update live.")
