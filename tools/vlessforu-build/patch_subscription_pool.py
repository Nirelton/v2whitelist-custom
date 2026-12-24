#!/usr/bin/env python3
"""Build a definitive source-subscription set from published and pending custom stores."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
repo_matches = [
    p for p in root.rglob("ServerRepository.smali")
    if p.as_posix().endswith("/com/vlessforu/vpn/data/ServerRepository.smali")
    and any(part.startswith("smali") for part in p.relative_to(root).parts)
]
if not repo_matches:
    candidates = [p for p in root.rglob("ServerRepository.smali") if p.as_posix().endswith("/com/vlessforu/vpn/data/ServerRepository.smali")]
    raise SystemExit("ServerRepository.smali not found under multidex folders; candidates=" + repr([str(p) for p in candidates]))
# A class must be unique across dex at runtime. If Apktool exposes duplicate copies,
# patch the copy with the repository API used by this build and fail on ambiguity.
repo_matches.sort(key=lambda p: (p.parent.parent.parent.parent.name != "smali", str(p)))
preferred = [p for p in repo_matches if ".method public static loadServers(" in p.read_text(encoding="utf-8")]
if len(preferred) != 1:
    raise SystemExit("Expected one canonical ServerRepository with loadServers(); found " + repr([str(p) for p in repo_matches]))
repo_file = preferred[0]
print("Repository patch target:", repo_file, "copies:", [str(p) for p in repo_matches])
s = repo_file.read_text(encoding="utf-8")

def replace_method(source, signature, replacement):
    a = source.find(signature)
    if a < 0:
        raise SystemExit("Method not found: " + signature)
    b = source.find(".end method", a)
    if b < 0:
        raise SystemExit("Method terminator missing: " + signature)
    b += len(".end method")
    return source[:a] + replacement + source[b:]

sources = r""".method public static getAllSourceSubscriptions()Ljava/util/List;
 .locals 7
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V

 # Always include the built-in source, even before SubscriptionStore.publish().
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v1
 invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v2
 invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

 # Local/file-import source is separate from network subscriptions.
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
 move-result-object v1
 invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v2
 invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

 # Merge the published list in case it contains additional built-in or local entries.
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

 # _custom is the authoritative list of user-added subscriptions. Include it
 # even when the StateFlow published list has not been refreshed yet.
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
.end method""";

get_all = r""".method public static getAllSubscriptionServers()Ljava/util/List;
 .locals 10
 new-instance v0, Ljava/util/LinkedHashMap;
 invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
 move-result-object v1
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v8
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :pool_sub_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :pool_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v4
 if-eqz v4, :pool_sub_loop
 invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v5
 :pool_server_loop
 invoke-interface {v5}, Ljava/util/Iterator;->hasNext()Z
 move-result v6
 if-eqz v6, :pool_sub_loop
 invoke-interface {v5}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v6
 check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v7
 if-ne v7, v8, :pool_server_loop
 invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/WarpProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 move-result-object v7
 invoke-interface {v0, v7}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
 move-result v9
 if-nez v9, :pool_server_loop
 invoke-static {v6, v7}, Lcom/vlessforu/vpn/data/WarpProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
 move-result-object v6
 invoke-interface {v0, v7, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :pool_server_loop
 :pool_done
 new-instance v1, Ljava/util/ArrayList;
 invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
 move-result-object v2
 invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
 return-object v1
.end method""";

update_all = r""".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V
 .locals 6
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
 move-result-object v0
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :source_ping_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :source_ping_done
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v2}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v3
 if-eqz v3, :source_ping_loop
 invoke-static {p0, v3, v2}, Lcom/vlessforu/vpn/data/WarpProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;
 move-result-object v4
 invoke-interface {v4}, Ljava/util/Map;->isEmpty()Z
 move-result v5
 if-nez v5, :source_ping_loop
 invoke-static {v4, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V
 goto :source_ping_loop
 :source_ping_done
 return-void
.end method""";

def ensure_method(signature, body):
    global s
    if signature in s:
        s = replace_method(s, signature, body)
    else:
        s += "\n" + body + "\n"

ensure_method(".method public static getAllSourceSubscriptions()Ljava/util/List;", sources)
ensure_method(".method public static getAllSubscriptionServers()Ljava/util/List;", get_all)
ensure_method(".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V", update_all)

required = [
    "getAllSourceSubscriptions()Ljava/util/List;",
    "getAllSubscriptionServers()Ljava/util/List;",
    "updatePingsAllSubscriptions(Ljava/util/Map;)V",
    "SubscriptionStore;->_custom:Lkotlinx/coroutines/flow/StateFlowImpl;",
    "SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;",
    "ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;",
    "WarpProfile;->copyWithPoolId",
]
for token in required:
    if token not in s:
        raise SystemExit("Source-pool validation missing: " + token)

repo_file.write_text(s, encoding="utf-8")
print("Source pool now unions builtin, local, published subscriptions and _custom; scan and ping fan-out use the same unique source list.")
