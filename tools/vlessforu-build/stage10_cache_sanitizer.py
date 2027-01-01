#!/usr/bin/env python3
"""Remove stale merged-pool profiles from per-subscription caches (VFU Stage 10)."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not smali_dirs:
    raise SystemExit("No decoded smali directories")

def find(rel):
    found = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(found) > 1:
        raise SystemExit(f"Duplicate class {rel}: {found}")
    if found:
        return found[0]
    raise SystemExit(f"Required class missing: {rel}")

def replace_method(src, signature, replacement):
    a = src.find(signature)
    if a < 0:
        raise SystemExit(f"Method anchor missing: {signature}")
    b = src.find(".end method", a)
    if b < 0:
        raise SystemExit(f"Method end missing: {signature}")
    return src[:a] + replacement + src[b + len(".end method"):]

repo_path = find("com/vlessforu/vpn/data/ServerRepository.smali")
repo = repo_path.read_text(encoding="utf-8")

# Filter before the aggregate pool is constructed. Only legacy synthetic IDs are
# removed; ordinary source IDs and all profile fields remain untouched.
pool_sig = ".method public static getAllSubscriptionServers()Ljava/util/List;"
a = repo.find(pool_sig)
b = repo.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("getAllSubscriptionServers method missing")
pool_body = repo[a:b]
pool_anchor = """    if-eqz v4, :pool_sub_loop
    invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;"""
pool_insert = """    if-eqz v4, :pool_sub_loop
    invoke-static {v3, v4}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v4
    invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;"""
if "sanitizeSourceServers" not in pool_body:
    if pool_body.count(pool_anchor) != 1:
        raise SystemExit("aggregate pool sanitization anchor changed")
    pool_body = pool_body.replace(pool_anchor, pool_insert, 1)
    repo = repo[:a] + pool_body + repo[b:]

# Ping attribution must iterate the sanitized source-local list too.
ping_sig = ".method public static updatePingsAllSubscriptions(Ljava/util/Map;Z)V"
a = repo.find(ping_sig)
b = repo.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("updatePingsAllSubscriptions method missing")
ping_body = repo[a:b]
ping_anchor = """    invoke-static {v2, v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v3
    invoke-static {p0, v3, v2}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;"""
ping_insert = """    invoke-static {v2, v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v3
    invoke-static {v2, v3}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v3
    invoke-static {p0, v3, v2}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;"""
if "sanitizeSourceServers" not in ping_body:
    if ping_body.count(ping_anchor) != 1:
        raise SystemExit("ping source sanitization anchor changed")
    ping_body = ping_body.replace(ping_anchor, ping_insert, 1)
    repo = repo[:a] + ping_body + repo[b:]

# Source-specific subscription view must not expose legacy merged entries.
servers_sig = ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
a = repo.find(servers_sig)
b = repo.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("serversOf method missing")
servers_body = repo[a:b]
active_old = """    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;"""
active_new = """    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    move-object v2, v0
    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;"""
if "sanitizeSourceServers" not in servers_body:
    if servers_body.count(active_old) != 1:
        raise SystemExit("serversOf active-source anchor changed")
    servers_body = servers_body.replace(active_old, active_new, 1)
    active_load = """    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0"""
    active_clean = """    invoke-static {v2, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0"""
    if servers_body.count(active_load) < 2:
        raise SystemExit("serversOf active/custom source load anchors changed")
    servers_body = servers_body.replace(active_load, active_clean, 1)
    custom_check = """    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-eqz v0, :empty"""
    custom_check_new = """    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-eqz v0, :empty
    move-object v2, v0"""
    if servers_body.count(custom_check) != 1:
        raise SystemExit("serversOf custom-source anchor changed")
    servers_body = servers_body.replace(custom_check, custom_check_new, 1)
    custom_load = """    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0"""
    custom_clean = """    invoke-static {v2, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0"""
    if servers_body.count(custom_load) != 1:
        raise SystemExit("serversOf custom-source load anchor changed")
    servers_body = servers_body.replace(custom_load, custom_clean, 1)
    repo = repo[:a] + servers_body + repo[b:]

repo_path.write_text(repo, encoding="utf-8")

# The cleaner persists only when it actually removes stale synthetic entries.
helper_path = find("com/vlessforu/vpn/data/SubscriptionPoolProfile.smali")
helper = helper_path.read_text(encoding="utf-8")
method = r""".method public static sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    .locals 8
    if-eqz p1, :sanitize_return_input
    new-instance v0, Ljava/util/ArrayList;
    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V
    invoke-interface {p1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :sanitize_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :sanitize_done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v3
    const-string v4, "__pool__:"
    invoke-virtual {v3, v4}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v5
    if-nez v5, :sanitize_loop
    invoke-interface {v0, v2}, Ljava/util/List;->add(Ljava/lang/Object;)Z
    goto :sanitize_loop
    :sanitize_done
    invoke-interface {p1}, Ljava/util/Collection;->size()I
    move-result v6
    invoke-interface {v0}, Ljava/util/Collection;->size()I
    move-result v7
    if-eq v6, v7, :sanitize_return_clean
    invoke-static {p0, v0}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V
    :sanitize_return_clean
    return-object v0
    :sanitize_return_input
    return-object p1
.end method"""
if "sanitizeSourceServers" not in helper:
    helper = helper.rstrip() + "\n" + method + "\n"
    helper_path.write_text(helper, encoding="utf-8")

assert "SubscriptionPoolProfile;->sanitizeSourceServers" in repo
assert repo.count("SubscriptionPoolProfile;->sanitizeSourceServers") >= 3
assert "ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V" in helper
assert 'const-string v4, "__pool__:"' in helper
print("STAGE10_CACHE_SANITIZER_OK: legacy __pool__ entries filtered and persisted per source; aggregate pool, ping mapping and source views sanitized")
