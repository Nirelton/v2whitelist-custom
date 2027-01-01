#!/usr/bin/env python3
"""Stage 17: make source rows obey the exact scan eligibility predicate and emit per-source diagnostics."""
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs: raise SystemExit("No smali directories")
def find(rel):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)>1: raise SystemExit(f"Expected at most one {rel}, found {hits}")
    if hits: return hits[0]
    p=dirs[0]/rel
    p.parent.mkdir(parents=True,exist_ok=True)
    return p
def region(src,sig):
    a=src.find(sig); b=src.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing "+sig)
    return a,b,src[a:b]
def replace_method(src,sig,new):
    a,b,_=region(src,sig)
    return src[:a]+new+src[b+len(".end method"):]

repo_path=find("com/vlessforu/vpn/data/ServerRepository.smali")
repo=repo_path.read_text(encoding="utf-8")
servers_sig=".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
servers=r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 7
    const-string v0, "local"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0
    :source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :source_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :source_empty
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v3, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v3
    if-eqz v3, :source_loop
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :source_empty
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :source_empty
    sget-object v4, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v2, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0
    :source_empty
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
repo=replace_method(repo,servers_sig,servers)
repo_path.write_text(repo,encoding="utf-8")

# A single log line per source makes the decision visible without exposing URLs or credentials.
diag_path=find("com/vlessforu/vpn/data/ScanPoolDiagnostics.smali")
diag_path.write_text(r""".class public final Lcom/vlessforu/vpn/data/ScanPoolDiagnostics;
.super Ljava/lang/Object;
.method public static logSource(Lcom/vlessforu/vpn/data/Subscription;ZZI)V
    .locals 4
    new-instance v0, Ljava/lang/StringBuilder;
    const-string v1, "source="
    invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    const-string v1, " enabled="
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Z)Ljava/lang/StringBuilder;
    const-string v1, " modeIncluded="
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v0, p2}, Ljava/lang/StringBuilder;->append(Z)Ljava/lang/StringBuilder;
    const-string v1, " profiles="
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    invoke-virtual {v0, p3}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    const-string v1, "VFU_SCAN_POOL"
    invoke-static {v1, v0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method
.method public static logScanInput(Ljava/util/List;)V
    .locals 3
    invoke-interface {p0}, Ljava/util/List;->size()I
    move-result v0
    new-instance v1, Ljava/lang/StringBuilder;
    const-string v2, "testPingAll input profiles="
    invoke-direct {v1, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v1, v0}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    const-string v1, "VFU_SCAN_POOL"
    invoke-static {v1, v0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method
""",encoding="utf-8")

# Replace pool builder with explicit diagnostics for disabled, mode-filtered and included sources.
pool_sig=".method public static getAllSubscriptionServers()Ljava/util/List;"
pool=r""".method public static getAllSubscriptionServers()Ljava/util/List;
    .locals 13
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v1
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :pool_source_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :pool_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v4
    if-eqz v4, :pool_disabled
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v5
    if-eqz v5, :pool_mode_excluded
    sget-object v6, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v6
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v6
    invoke-interface {v6}, Ljava/util/List;->size()I
    move-result v7
    const/4 v8, 0x1
    invoke-static {v3, v4, v5, v7}, Lcom/vlessforu/vpn/data/ScanPoolDiagnostics;->logSource(Lcom/vlessforu/vpn/data/Subscription;ZZI)V
    invoke-interface {v6}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v9
    :pool_profile_loop
    invoke-interface {v9}, Ljava/util/Iterator;->hasNext()Z
    move-result v10
    if-eqz v10, :pool_source_loop
    invoke-interface {v9}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v10
    check-cast v10, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v3, v10}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v11
    invoke-interface {v0, v11}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v12
    if-nez v12, :pool_profile_loop
    invoke-static {v10, v11}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
    move-result-object v10
    invoke-interface {v0, v11, v10}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :pool_profile_loop
    :pool_disabled
    const/4 v5, 0x0
    const/4 v7, 0x0
    invoke-static {v3, v4, v5, v7}, Lcom/vlessforu/vpn/data/ScanPoolDiagnostics;->logSource(Lcom/vlessforu/vpn/data/Subscription;ZZI)V
    goto :pool_source_loop
    :pool_mode_excluded
    const/4 v7, 0x0
    invoke-static {v3, v4, v5, v7}, Lcom/vlessforu/vpn/data/ScanPoolDiagnostics;->logSource(Lcom/vlessforu/vpn/data/Subscription;ZZI)V
    goto :pool_source_loop
    :pool_done
    new-instance v1, Ljava/util/ArrayList;
    invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
    move-result-object v2
    invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    return-object v1
.end method"""
repo=replace_method(repo,pool_sig,pool)
repo_path.write_text(repo,encoding="utf-8")

main_path=find("com/vlessforu/vpn/ui/MainViewModel.smali")
main=main_path.read_text(encoding="utf-8")
scan_sig=".method public final testPingAll(Ljava/util/List;)V"
a,b,body=region(main,scan_sig)
anchor="    move-result-object p1"
if "ScanPoolDiagnostics;->logScanInput" not in body:
    i=body.find(anchor)
    if i<0: raise SystemExit("testPingAll result anchor missing")
    j=i+len(anchor)
    body=body[:j]+"\n    invoke-static {p1}, Lcom/vlessforu/vpn/data/ScanPoolDiagnostics;->logScanInput(Ljava/util/List;)V"+body[j:]
main=main[:a]+body+main[b:]
main_path.write_text(main,encoding="utf-8")

# Assertions: both the server list and scan pool share exactly the same predicates.
repo=repo_path.read_text(encoding="utf-8")
_,_,view=region(repo,servers_sig)
for token in ("SubscriptionScanStore;->isEnabled","SubscriptionFilterStore;->shouldInclude","sanitizeSourceServers"):
    assert token in view
_,_,pool_body=region(repo,pool_sig)
for token in ("SubscriptionScanStore;->isEnabled","SubscriptionFilterStore;->shouldInclude","ScanPoolDiagnostics;->logSource"):
    assert token in pool_body
main=main_path.read_text(encoding="utf-8")
_,_,scan=region(main,scan_sig)
assert "ScanPoolDiagnostics;->logScanInput" in scan
print("STAGE17_OK: builtin/source server rows now use scan eligibility; per-source enabled/mode/profile counts logged; scan input count logged")

# ---------- Stage 18: one live filtered source of truth for scanner and UI ----------
repo_path=find("com/vlessforu/vpn/data/ServerRepository.smali")
repo=repo_path.read_text(encoding="utf-8")

# Do not read the cached aggregate _servers StateFlow here. It can lag behind
# an individual subscription refresh. Rebuild candidates from every enabled
# source and the current live BLACK/WHITE assignment, then merge local tunnels.
get_usable=r""".method public static getUsable()Ljava/util/List;
    .locals 4
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_own:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/util/List;
    sget-object v1, Lcom/vlessforu/vpn/data/ServerRepository;->_ownExcludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/util/Set;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object v2
    sget-object v1, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/util/Set;
    invoke-static {v2, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v2
    invoke-static {v0, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->join(Ljava/util/List;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0
.end method"""
repo=replace_method(repo,".method public static getUsable()Ljava/util/List;",get_usable)

# The main server list and NetworkProbe now read the exact same live pool.
get_current=r""".method public static getCurrent()Ljava/util/List;
    .locals 1
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getUsable()Ljava/util/List;
    move-result-object v0
    return-object v0
.end method"""
repo=replace_method(repo,".method public static getCurrent()Ljava/util/List;",get_current)

# Source-specific list/count applies the same source enablement, BLACK/WHITE
# assignment and country exclusions as the aggregate scan candidates.
servers_sig=".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
servers=r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 7
    const-string v0, "local"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0
    :source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :source_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :source_empty
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v3, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v3
    if-eqz v3, :source_loop
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :source_empty
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :source_empty
    sget-object v4, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v2, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    sget-object v4, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v4}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Ljava/util/Set;
    invoke-static {v0, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0
    return-object v0
    :source_empty
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
repo=replace_method(repo,servers_sig,servers)
repo_path.write_text(repo,encoding="utf-8")

# Keep diagnostics in the in-app report so they are usable without root/logcat.
diag_path=find("com/vlessforu/vpn/data/ScanPoolDiagnostics.smali")
diag=diag_path.read_text(encoding="utf-8")
for signature in (".method public static logSource(", ".method public static logScanInput("):
    a=diag.find(signature); b=diag.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing diagnostic method "+signature)
    body=diag[a:b]
    if "AppLog;->log" not in body:
        anchor="    invoke-static {v1, v0}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I"
        if anchor not in body: raise SystemExit("Missing Log.i anchor "+signature)
        body=body.replace(anchor,anchor+"\n    const/4 v2, 0x4\n    const/4 v3, 0x0\n    invoke-static {v2, v1, v0, v3}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V",1)
        if signature.endswith("logScanInput("): body=body.replace(".locals 3",".locals 4",1)
        diag=diag[:a]+body+diag[b:]
diag_path.write_text(diag,encoding="utf-8")

repo=repo_path.read_text(encoding="utf-8")
def method_body(src,sig):
    a=src.find(sig); b=src.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing "+sig)
    return src[a:b]
usable=method_body(repo,".method public static getUsable()Ljava/util/List;")
assert "getAllSubscriptionServers()Ljava/util/List;" in usable and "->_servers" not in usable
assert "withoutExcluded" in usable and "join" in usable
current=method_body(repo,".method public static getCurrent()Ljava/util/List;")
assert "getUsable()Ljava/util/List;" in current and "->_servers" not in current
view=method_body(repo,servers_sig)
for token in ("SubscriptionScanStore;->isEnabled","SubscriptionFilterStore;->shouldInclude","withoutExcluded"):
    assert token in view
assert "AppLog;->log" in diag_path.read_text(encoding="utf-8")
print("STAGE18_OK: scanner, main list and per-source list share live enabled+BLACK/WHITE+country-filtered pool; diagnostics exported in app report")


# STAGE19_PIPELINE_RUNNER: the existing workflow already executes this file.
# Chain the previously unreferenced Stage18 patch and the builtin-aware Stage19
# patch here, so the produced APK actually contains both stages.
import runpy
import sys as _sys
_stage_dir = Path(__file__).resolve().parent
for _stage in (
    "stage18_unified_scan_visible_pool.py",
    "stage19_builtin_mode_filter.py",
    "stage20_source_aware_selector.py",
    "stage21_reconnect_guard.py",
    "stage22_reconnect_discovery.py",
):
    _stage_path = _stage_dir / _stage
    if not _stage_path.is_file():
        raise SystemExit("Required stage missing: " + str(_stage_path))
    print("STAGE19_PIPELINE_RUNNER: applying " + _stage)
    _sys.argv = [str(_stage_path), str(root)]
    runpy.run_path(str(_stage_path), run_name="__main__")
