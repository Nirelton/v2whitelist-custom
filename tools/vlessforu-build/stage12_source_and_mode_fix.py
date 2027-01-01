#!/usr/bin/env python3
"""Stage 12: exact subscription server views and live BLACK/WHITE scenario filtering."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not smali_dirs:
    raise SystemExit("No decoded smali directories")

def find(rel):
    matches = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one {rel}; found {matches}")
    return matches[0]

def region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit(f"Method missing: {signature}")
    return a, b, src[a:b]

# 1) A source row must always resolve its own ID directly. Never use the active
# subscription, the aggregate _servers flow, or an iteration-order fallback.
repo_path = find("com/vlessforu/vpn/data/ServerRepository.smali")
repo = repo_path.read_text(encoding="utf-8")
sig = ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
a, b, old = region(repo, sig)
replacement = r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 4
    const-string v0, "local"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :servers_exact_builtin
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0

    :servers_exact_builtin
    const-string v0, "builtin"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :servers_exact_user
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    goto :servers_exact_load

    :servers_exact_user
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-eqz v0, :servers_exact_empty

    :servers_exact_load
    sget-object v1, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v1
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0

    :servers_exact_empty
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
repo = repo[:a] + replacement + repo[b + len(".end method"):]
repo_path.write_text(repo, encoding="utf-8")

# 2) The import destination selector is per-subscription, but Stage 5's filter
# consulted a stale MMKV snapshot ("cached_is_whitelist_mode"). That snapshot
# was not updated by the native mode switch. Read the live StateFlow instead.
filter_path = find("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
filter_text = filter_path.read_text(encoding="utf-8")
filter_sig = ".method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z"
fa, fb, _ = region(filter_text, filter_sig)
filter_method = r""".method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 5
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "sub_scenario_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const/4 v2, 0x3
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeInt(Ljava/lang/String;I)I
    move-result v3
    const/4 v1, 0x3
    if-ne v3, v1, :scenario_mode_check
    const/4 v0, 0x1
    return v0

    :scenario_mode_check
    invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->get_whitelistMode()Lkotlinx/coroutines/flow/StateFlowImpl;
    move-result-object v1
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/Boolean;
    invoke-virtual {v1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v4
    const/4 v1, 0x2
    if-ne v3, v1, :scenario_blacklist_only
    return v4

    :scenario_blacklist_only
    const/4 v1, 0x1
    if-ne v3, v1, :scenario_include
    if-nez v4, :scenario_exclude

    :scenario_include
    const/4 v0, 0x1
    return v0

    :scenario_exclude
    const/4 v0, 0x0
    return v0
.end method"""
filter_text = filter_text[:fa] + filter_method + filter_text[fb + len(".end method"):]
filter_path.write_text(filter_text, encoding="utf-8")

# Fail closed: source view must not depend on active source or merged pool;
# mode assignment must read the live BLACK/WHITE state, not the stale cache.
repo = repo_path.read_text(encoding="utf-8")
_, _, view = region(repo, sig)
for forbidden in ("SubscriptionStore;->getActive()", "ServerRepository;->_servers", "getAllSourceSubscriptions"):
    assert forbidden not in view, forbidden
for required in ("SubscriptionStore;->builtin()", "SubscriptionStore;->get(Ljava/lang/String;)",
                 "ServerRepository;->loadServers", "SubscriptionPoolProfile;->sanitizeSourceServers"):
    assert required in view, required
filter_text = filter_path.read_text(encoding="utf-8")
_, _, mode_filter = region(filter_text, filter_sig)
assert "NetworkProbe;->get_whitelistMode()" in mode_filter
assert "cached_is_whitelist_mode" not in mode_filter
assert "MMKV;->decodeInt" in mode_filter
assert "if-ne v3, v1, :scenario_mode_check" in mode_filter
print("STAGE12_SOURCE_AND_MODE_OK: exact per-ID source list; live BLACK/WHITE assignment filtering")
