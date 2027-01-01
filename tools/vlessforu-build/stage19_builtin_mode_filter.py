#!/usr/bin/env python3
"""Stage 19: preserve VlessForU's builtin per-profile whitelist rule.

Ordinary subscriptions use their explicit BLACK/WHITE assignment. The builtin
source is different: it participates in both modes, and in whitelist mode its
LTE candidates are preferred exactly as in the stock selector. If no builtin
LTE candidates exist, keep the complete builtin set (stock fallback).
The same filtered source list feeds the main UI and the scanner.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

def find(rel):
    hits = [d / rel for d in dirs if (d / rel).is_file()]
    if len(hits) > 1:
        raise SystemExit(f"Expected at most one {rel}, found {hits}")
    if hits:
        return hits[0]
    p = dirs[0] / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def region(src, sig):
    a = src.find(sig)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + sig)
    return a, b, src[a:b]

def replace_method(src, sig, new):
    a, b, _ = region(src, sig)
    return src[:a] + new + src[b + len(".end method"):]

# Shared helper: only builtin profiles are subject to this profile-level rule.
# The current NetworkProbe StateFlow already reflects the live manual/automatic
# whitelist decision; do not call the suspending whitelistForServerChoice here.
helper_path = find("com/vlessforu/vpn/data/BuiltinScanFilter.smali")
helper_path.write_text(r""".class public final Lcom/vlessforu/vpn/data/BuiltinScanFilter;
.super Ljava/lang/Object;

.method public static apply(Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    .locals 8
    invoke-virtual {p1}, Lcom/vlessforu/vpn/data/Subscription;->isBuiltin()Z
    move-result v0
    if-eqz v0, :return_original
    invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->get_whitelistMode()Lkotlinx/coroutines/flow/StateFlowImpl;
    move-result-object v0
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Boolean;
    invoke-virtual {v0}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    if-eqz v0, :return_original

    # First detect whether this builtin source has at least one LTE profile.
    const/4 v1, 0x0
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :probe_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :probe_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v3}, Lcom/vlessforu/vpn/core/ServerProfile;->isLte()Z
    move-result v4
    if-eqz v4, :probe_loop
    const/4 v1, 0x1
    goto :probe_done
    :probe_done
    # Match stock fallback: if no builtin LTE exists, retain all profiles.
    if-eqz v1, :return_original

    new-instance v5, Ljava/util/ArrayList;
    invoke-direct {v5}, Ljava/util/ArrayList;-><init>()V
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :filter_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :filter_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v3}, Lcom/vlessforu/vpn/core/ServerProfile;->isLte()Z
    move-result v4
    if-eqz v4, :filter_loop
    invoke-interface {v5, v3}, Ljava/util/List;->add(Ljava/lang/Object;)Z
    goto :filter_loop
    :filter_done
    return-object v5

    :return_original
    return-object p0
.end method
""", encoding="utf-8")

repo_path = find("com/vlessforu/vpn/data/ServerRepository.smali")
repo = repo_path.read_text(encoding="utf-8")
pool_sig = ".method public static getAllSubscriptionServers()Ljava/util/List;"
pool = r""".method public static getAllSubscriptionServers()Ljava/util/List;
    .locals 13
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v1
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :stage19_source_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :stage19_pool_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;

    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v4
    if-eqz v4, :stage19_source_loop

    # Builtin is not a normal subscription assignment. It is always eligible
    # in both modes, then receives the profile-level LTE whitelist filter.
    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isBuiltin()Z
    move-result v5
    if-eqz v5, :stage19_normal_assignment
    const/4 v5, 0x1
    goto :stage19_assignment_ready
    :stage19_normal_assignment
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v5
    :stage19_assignment_ready
    if-eqz v5, :stage19_source_loop

    sget-object v6, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v6
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v6
    invoke-static {v6, v3}, Lcom/vlessforu/vpn/data/BuiltinScanFilter;->apply(Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v6
    invoke-interface {v6}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v7
    :stage19_profile_loop
    invoke-interface {v7}, Ljava/util/Iterator;->hasNext()Z
    move-result v8
    if-eqz v8, :stage19_source_loop
    invoke-interface {v7}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v8
    check-cast v8, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v3, v8}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v9
    invoke-interface {v0, v9}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v10
    if-nez v10, :stage19_profile_loop
    invoke-static {v8, v9}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
    move-result-object v8
    invoke-interface {v0, v9, v8}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :stage19_profile_loop
    :stage19_pool_done
    new-instance v1, Ljava/util/ArrayList;
    invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
    move-result-object v2
    invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    return-object v1
.end method"""
repo = replace_method(repo, pool_sig, pool)

# Source details sheet uses the same predicate as the aggregate scanner.
view_sig = ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
view = r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 7
    const-string v0, "local"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :stage19_source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0

    :stage19_source_lookup
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :stage19_view_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :stage19_view_empty
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v3, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v3
    if-eqz v3, :stage19_view_loop

    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :stage19_view_empty
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->isBuiltin()Z
    move-result v3
    if-eqz v3, :stage19_view_normal_assignment
    const/4 v3, 0x1
    goto :stage19_view_assignment_ready
    :stage19_view_normal_assignment
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    :stage19_view_assignment_ready
    if-eqz v3, :stage19_view_empty

    sget-object v4, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v2, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v0, v2}, Lcom/vlessforu/vpn/data/BuiltinScanFilter;->apply(Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v0
    sget-object v4, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v4}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Ljava/util/Set;
    invoke-static {v0, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0
    return-object v0

    :stage19_view_empty
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
repo = replace_method(repo, view_sig, view)
repo_path.write_text(repo, encoding="utf-8")

# Static regression checks: builtin bypasses subscription assignment; regular
# sources do not; both scanner and UI call the same builtin profile filter.
repo = repo_path.read_text(encoding="utf-8")
_, _, pool_body = region(repo, pool_sig)
_, _, view_body = region(repo, view_sig)
for body in (pool_body, view_body):
    assert "Subscription;->isBuiltin()Z" in body
    assert "SubscriptionFilterStore;->shouldInclude" in body
    assert "BuiltinScanFilter;->apply" in body
    assert "SubscriptionScanStore;->isEnabled" in body
assert pool_body.index("Subscription;->isBuiltin()Z") < pool_body.index("SubscriptionFilterStore;->shouldInclude")
assert view_body.index("Subscription;->isBuiltin()Z") < view_body.index("SubscriptionFilterStore;->shouldInclude")
helper = helper_path.read_text(encoding="utf-8")
assert "NetworkProbe;->get_whitelistMode" in helper
assert "ServerProfile;->isLte()Z" in helper
assert "if-eqz v1, :return_original" in helper
print("STAGE19_OK: builtin bypasses normal subscription assignment and gets LTE whitelist filtering; normal subscriptions retain BLACK/WHITE assignment; scanner and source UI share the same filtered profiles")
