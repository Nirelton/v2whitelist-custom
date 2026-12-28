#!/usr/bin/env python3
from pathlib import Path
import sys

root=Path(sys.argv[1])

def smali(relative):
    matches=sorted(p/relative for p in root.iterdir()
                   if p.is_dir() and p.name.startswith("smali") and (p/relative).is_file())
    if len(matches)==1:
        return matches[0]
    if len(matches)>1:
        raise SystemExit("Ambiguous multidex smali file: "+relative+" -> "+str(matches))
    p=root/"smali"/relative
    raise SystemExit("Required smali file missing in all dex directories: "+str(p))

def region(src,signature):
    a=src.find(signature)
    b=src.find(".end method",a)
    if a<0 or b<0:
        raise SystemExit("Method not found: "+signature)
    return a,b+len(".end method"),src[a:b+len(".end method")]

def replace_method(path,signature,replacement):
    src=path.read_text(encoding="utf-8")
    a,b,_=region(src,signature)
    path.write_text(src[:a]+replacement+src[b:],encoding="utf-8")

warp_path=smali("com/vlessforu/vpn/data/WarpProfile.smali")
warp=warp_path.read_text(encoding="utf-8")

# Separate WARP configs are serialized under their own MMKV key.
ensure_migrated=""".method public static ensureMigrated()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "warp_profiles_migrated"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    if-eqz v0, :warp_migrate_now
    return-void
    :warp_migrate_now
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->migrateLocal()V
    return-void
.end method"""
migrate_local=""".method public static migrateLocal()V
    .locals 10
    # Mark first to prevent recursion when a WARP-mode pool is rebuilt below.
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "warp_profiles_migrated"
    const/4 v2, 0x1
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Z)Z

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v1
    if-eqz v1, :warp_migrate_done
    new-instance v2, Ljava/util/ArrayList;
    invoke-direct {v2}, Ljava/util/ArrayList;-><init>()V
    new-instance v3, Ljava/util/ArrayList;
    invoke-direct {v3}, Ljava/util/ArrayList;-><init>()V
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v4
    :warp_migrate_loop
    invoke-interface {v4}, Ljava/util/Iterator;->hasNext()Z
    move-result v5
    if-eqz v5, :warp_migrate_split_done
    invoke-interface {v4}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v5
    check-cast v5, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v5}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v6
    if-eqz v6, :warp_migrate_normal
    invoke-virtual {v3, v5}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :warp_migrate_loop
    :warp_migrate_normal
    invoke-virtual {v2, v5}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :warp_migrate_loop

    :warp_migrate_split_done
    invoke-interface {v3}, Ljava/util/List;->isEmpty()Z
    move-result v4
    if-eqz v4, :warp_migrate_store
    goto :warp_migrate_done

    :warp_migrate_store
    invoke-static {v3}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;
    move-result-object v3
    invoke-static {v3}, Lcom/vlessforu/vpn/data/WarpProfile;->saveSeparate(Ljava/util/List;)V
    invoke-static {v0, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V

    sget-object v4, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
    invoke-virtual {v2}, Ljava/util/ArrayList;->size()I
    move-result v5
    invoke-virtual {v4}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    sget-object v6, Lcom/vlessforu/vpn/data/Prefs;->localTunnelCount$delegate:Lokio/PriorityQueue;
    sget-object v7, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
    const/16 v8, 0x2b
    aget-object v7, v7, v8
    invoke-virtual {v6, v4, v7, v5}, Lokio/PriorityQueue;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;I)V
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->publish()V

    sget-object v4, Lcom/vlessforu/vpn/data/SubscriptionStore;->activeId:Lkotlinx/coroutines/flow/ReadonlyStateFlow;
    iget-object v4, v4, Lkotlinx/coroutines/flow/ReadonlyStateFlow;->$$delegate_0:Lkotlinx/coroutines/flow/StateFlow;
    invoke-interface {v4}, Lkotlinx/coroutines/flow/StateFlow;->getValue()Ljava/lang/Object;
    move-result-object v4
    const-string v5, "local"
    invoke-static {v4, v5}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z
    move-result v4
    if-eqz v4, :warp_migrate_active_done
    sget-object v4, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v4}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    const/4 v5, 0x0
    invoke-virtual {v4, v5, v2}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    :warp_migrate_active_done
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v4
    if-eqz v4, :warp_migrate_done
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    :warp_migrate_done
    return-void
.end method"""
load_separate=""".method public static loadSeparate()Ljava/util/List;
    .locals 5
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->ensureMigrated()V
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "warp_profiles_json"
    const-string v2, "[]"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    const-string v1, "warp"
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->decode(Ljava/lang/String;Ljava/lang/String;)Ljava/util/List;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0
.end method"""
save_separate=""".method public static saveSeparate(Ljava/util/List;)V
    .locals 3
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->gson:Lcom/google/gson/Gson;
    invoke-virtual {v0, p0}, Lcom/google/gson/Gson;->toJson(Ljava/lang/Object;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v2, "warp_profiles_json"
    invoke-virtual {v0, v2, v1}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    invoke-virtual {v0}, Lcom/tencent/mmkv/MMKV;->sync()V
    return-void
.end method"""
has_any=""".method public static hasAny()Z
    .locals 1
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->isEmpty()Z
    move-result v0
    xor-int/lit8 v0, v0, 0x1
    return v0
.end method"""
is_all_warp=""".method public static isAllWarp(Ljava/util/List;)Z
    .locals 4
    invoke-interface {p0}, Ljava/util/List;->isEmpty()Z
    move-result v0
    if-eqz v0, :warp_all_check
    const/4 v0, 0x1
    return v0
    :warp_all_check
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :warp_all_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :warp_all_yes
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v3
    if-eqz v3, :warp_all_no
    goto :warp_all_loop
    :warp_all_yes
    const/4 v0, 0x1
    return v0
    :warp_all_no
    const/4 v0, 0x0
    return v0
.end method"""
separate_local=""".method public static separateLocal(Ljava/util/List;)Ljava/util/ArrayList;
    .locals 8
    new-instance v0, Ljava/util/ArrayList;
    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V
    new-instance v1, Ljava/util/ArrayList;
    invoke-direct {v1}, Ljava/util/ArrayList;-><init>()V
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v2
    invoke-virtual {v1, v2}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v2
    invoke-static {v2}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v2
    if-eqz v2, :warp_separate_input
    invoke-interface {v2}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v3
    :warp_separate_old_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4
    if-eqz v4, :warp_separate_input
    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v4}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v5
    if-eqz v5, :warp_separate_old_loop
    invoke-virtual {v1, v4}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :warp_separate_old_loop

    :warp_separate_input
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :warp_separate_input_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :warp_separate_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v3}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v4
    if-eqz v4, :warp_separate_normal
    invoke-virtual {v1, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :warp_separate_input_loop
    :warp_separate_normal
    invoke-virtual {v0, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :warp_separate_input_loop

    :warp_separate_done
    invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;
    move-result-object v1
    invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpProfile;->saveSeparate(Ljava/util/List;)V
    return-object v0
.end method"""

# Install/replace all helper methods.
for sig,body in [
    (".method public static ensureMigrated()V",ensure_migrated),
    (".method public static migrateLocal()V",migrate_local),
    (".method public static loadSeparate()Ljava/util/List;",load_separate),
    (".method public static saveSeparate(Ljava/util/List;)V",save_separate),
    (".method public static hasAny()Z",has_any),
    (".method public static isAllWarp(Ljava/util/List;)Z",is_all_warp),
    (".method public static separateLocal(Ljava/util/List;)Ljava/util/ArrayList;",separate_local),
]:
    if sig in warp:
        a,b,_=region(warp,sig)
        warp=warp[:a]+body+warp[b:]
    else:
        warp+="\n"+body+"\n"
warp_path.write_text(warp,encoding="utf-8")

# The local import path now splits WARP profiles into a dedicated store.
repo_path=smali("com/vlessforu/vpn/data/ServerRepository.smali")
repo_src=repo_path.read_text(encoding="utf-8")
store_local=""".method public static storeLocal(Ljava/util/ArrayList;)V
    .locals 6
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :store_local_normal
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->isAllWarp(Ljava/util/List;)Z
    move-result v0
    if-eqz v0, :store_local_normal

    # In WARP mode this list is the separate WARP list. Merge imports; empty means clear all.
    invoke-interface {p0}, Ljava/util/List;->isEmpty()Z
    move-result v0
    if-eqz v0, :store_local_warp_merge
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->saveSeparate(Ljava/util/List;)V
    goto :store_local_warp_update
    :store_local_warp_merge
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v1
    new-instance v2, Ljava/util/ArrayList;
    invoke-direct {v2}, Ljava/util/ArrayList;-><init>()V
    invoke-virtual {v2, v1}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    invoke-virtual {v2, p0}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->dedupe(Ljava/util/List;)Ljava/util/List;
    move-result-object v2
    invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->saveSeparate(Ljava/util/List;)V

    :store_local_warp_update
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v5
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    const/4 v1, 0x0
    invoke-virtual {v0, v1, v5}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    invoke-interface {v5}, Ljava/util/List;->isEmpty()Z
    move-result v0
    if-eqz v0, :store_local_done
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->restorePreviousMode()V
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    goto :store_local_done

    :store_local_normal
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->separateLocal(Ljava/util/List;)Ljava/util/ArrayList;
    move-result-object v5
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {v0, v5}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V

    sget-object v0, Lcom/vlessforu/vpn/data/Prefs;->INSTANCE:Lcom/vlessforu/vpn/data/Prefs;
    invoke-virtual {v5}, Ljava/util/ArrayList;->size()I
    move-result v1
    invoke-virtual {v0}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    sget-object v2, Lcom/vlessforu/vpn/data/Prefs;->localTunnelCount$delegate:Lokio/PriorityQueue;
    sget-object v3, Lcom/vlessforu/vpn/data/Prefs;->$$delegatedProperties:[Lkotlin/reflect/KProperty;
    const/16 v4, 0x2b
    aget-object v3, v3, v4
    invoke-virtual {v2, v0, v3, v1}, Lokio/PriorityQueue;->setValue(Ljava/lang/Object;Lkotlin/reflect/KProperty;I)V
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->publish()V

    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->activeId:Lkotlinx/coroutines/flow/ReadonlyStateFlow;
    iget-object v0, v0, Lkotlinx/coroutines/flow/ReadonlyStateFlow;->$$delegate_0:Lkotlinx/coroutines/flow/StateFlow;
    invoke-interface {v0}, Lkotlinx/coroutines/flow/StateFlow;->getValue()Ljava/lang/Object;
    move-result-object v0
    const-string v1, "local"
    invoke-static {v0, v1}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :store_local_active_done
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    const/4 v1, 0x0
    invoke-virtual {v0, v1, v5}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    :store_local_active_done
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :store_local_done
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    :store_local_done
    return-void
.end method"""
replace_method(repo_path,".method public static storeLocal(Ljava/util/ArrayList;)V",store_local)

# WARP mode returns only the dedicated WARP config store; it no longer walks subscriptions.
repo_src=repo_path.read_text(encoding="utf-8")
pool_sig=".method public static getAllSubscriptionServers()Ljava/util/List;"
a,b,pool=region(repo_src,pool_sig)
anchor="""    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v8"""
insert=anchor+"""
    if-eqz v8, :vfu_normal_pool_start
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v1
    return-object v1
    :vfu_normal_pool_start"""
if "WarpProfile;->loadSeparate()Ljava/util/List;" not in pool:
    if pool.count(anchor)!=1:
        raise SystemExit("WARP pool mode anchor changed")
    pool=pool.replace(anchor,insert,1)
    repo_src=repo_src[:a]+pool+repo_src[b:]
    repo_path.write_text(repo_src,encoding="utf-8")

# Keep a stable manual filter mode while Auto/WARP temporarily override it.
store_path=smali("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
store=store_path.read_text(encoding="utf-8")
get_manual=""".method public static getManualMode()Ljava/lang/String;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_manual_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method"""
set_manual=""".method public static setManualMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_manual_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method"""
for sig,body in [
 (".method public static getManualMode()Ljava/lang/String;",get_manual),
 (".method public static setManualMode(Ljava/lang/String;)V",set_manual)
]:
    if sig in store:
        a,b,_=region(store,sig);store=store[:a]+body+store[b:]
    else:
        store+="\n"+body+"\n"
store_path.write_text(store,encoding="utf-8")

# Legacy Auto/Blacklist callbacks are not part of the original four-mode selector.
# Older APK patch paths may still have these classes; update them only when present.
auto_cb_path=root/"smali/com/vlessforu/vpn/ui/AutoModeToggleCallback.smali"
auto_cb=""".method public bridge synthetic invoke()Ljava/lang/Object;
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :auto_set_enabled
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getManualMode()Ljava/lang/String;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    goto :auto_disable_warp
    :auto_set_enabled
    const-string v0, "auto"
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    :auto_disable_warp
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method"""
if auto_cb_path.is_file():
    replace_method(auto_cb_path,".method public bridge synthetic invoke()Ljava/lang/Object;",auto_cb)

mode_cb_path=root/"smali/com/vlessforu/vpn/ui/ModeFilterCallback.smali"
if mode_cb_path.is_file():
    mode_cb=mode_cb_path.read_text(encoding="utf-8")
    mode_sig=".method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;"
    mode_cb_method=""".method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 4
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-nez v2, :mode_filter_blocked
    const-string v1, "warp"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_filter_apply
    :mode_filter_blocked
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :mode_filter_apply
    check-cast p1, Ljava/lang/Boolean;
    invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    if-eqz v0, :mode_filter_blacklist
    const-string v1, "whitelist"
    goto :mode_filter_save
    :mode_filter_blacklist
    const-string v1, "blacklist"
    :mode_filter_save
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ModeFilterCallback;->original:Lkotlin/jvm/functions/Function1;
    invoke-interface {v0, p1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    return-object v0
.end method"""
    if mode_sig in mode_cb:
        replace_method(mode_cb_path,mode_sig,mode_cb_method)
    else:
        raise SystemExit("ModeFilterCallback invoke method is missing")

# Assertions: WARP is separate, normal local subscriptions no longer contain it.
warp=warp_path.read_text(encoding="utf-8")
assert "WarpProfile;->loadSeparate()Ljava/util/List;" in warp
assert ".method public static separateLocal(Ljava/util/List;)Ljava/util/ArrayList;" in warp
assert "WarpProfile;->saveSeparate(Ljava/util/List;)V" in warp
repo_src=repo_path.read_text(encoding="utf-8")
_,_,store_body=region(repo_src,".method public static storeLocal(Ljava/util/ArrayList;)V")
assert "WarpProfile;->separateLocal" in store_body and "WarpProfile;->isAllWarp" in store_body
_,_,pool=region(repo_src,pool_sig)
assert "WarpProfile;->loadSeparate()Ljava/util/List;" in pool
assert pool.index("WarpProfile;->loadSeparate()Ljava/util/List;") < pool.index(":scan_sources_loop")
store_src=store_path.read_text(encoding="utf-8")
assert ".method public static getManualMode()Ljava/lang/String;" in store_src
assert ".method public static setManualMode(Ljava/lang/String;)V" in store_src
print("WARP configs migrated from local storage into a dedicated MMKV list; WARP mode now scans only that list.")
