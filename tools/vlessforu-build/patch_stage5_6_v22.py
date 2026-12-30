#!/usr/bin/env python3
"""Stage 5+6 integration for the immutable VlessForU 2.2.0 smali layout."""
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
    p = smali_dirs[0] / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def read(rel):
    p = find(rel)
    if not p.is_file():
        raise SystemExit(f"Required source class missing: {rel}")
    return p, p.read_text(encoding="utf-8")

def write(rel, content):
    p = find(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p

def method_replace(src, signature, replacement):
    a = src.find(signature)
    if a < 0:
        raise SystemExit(f"Method anchor missing: {signature}")
    b = src.find(".end method", a)
    if b < 0:
        raise SystemExit(f"Method end missing: {signature}")
    return src[:a] + replacement + src[b + len(".end method"):]

# ---------- Stage 5: per-subscription scan switches ----------
write("com/vlessforu/vpn/data/SubscriptionScanStore.smali", r""".class public final Lcom/vlessforu/vpn/data/SubscriptionScanStore;
.super Ljava/lang/Object;
.method public static isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 3
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "vfu_scan_enabled_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const/4 v2, 0x1
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    return v0
.end method
.method public static setEnabled(Ljava/lang/String;Z)V
    .locals 2
    const-string v0, "vfu_scan_enabled_"
    invoke-virtual {v0, p0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v1
    invoke-virtual {v1, v0, p1}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Z)Z
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    return-void
.end method
""")

write("com/vlessforu/vpn/ui/SubscriptionScanToggleCallback.smali", r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final subscriptionId:Ljava/lang/String;
.field private final enabledState:Landroidx/compose/runtime/MutableState;
.method public constructor <init>(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;->subscriptionId:Ljava/lang/String;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;->enabledState:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    check-cast p1, Ljava/lang/Boolean;
    invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;->subscriptionId:Ljava/lang/String;
    invoke-static {v1, v0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setEnabled(Ljava/lang/String;Z)V
    invoke-static {v0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v0
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;->enabledState:Landroidx/compose/runtime/MutableState;
    invoke-interface {v1, v0}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""")

write("com/vlessforu/vpn/ui/SubscriptionScanToggleUi.smali", r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;
.super Ljava/lang/Object;
.method public static show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V
    .locals 8
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v0
    if-nez v0, :done
    const v0, 0x6f1b3a22
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {p1}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v1
    sget-object v2, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v1, v2, :state_ready
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v2
    invoke-static {v2}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v2
    invoke-static {v2}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v1
    invoke-virtual {p1, v1}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :state_ready
    check-cast v1, Landroidx/compose/runtime/MutableState;
    invoke-interface {v1}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Ljava/lang/Boolean;
    invoke-virtual {v2}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v2
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v6
    new-instance v3, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;
    invoke-direct {v3, v6, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;-><init>(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V
    const-string v0, "Сканировать подписку"
    const-string v1, "Включать её серверы в общий поиск"
    move-object v4, p1
    const/16 v5, 0x30
    invoke-static/range {v0 .. v5}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->LocalTunnelsSwitch(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V
    const/4 v0, 0x0
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    :done
    return-void
.end method
""")

# ---------- Stage 6: per-source destination assignment ----------
write("com/vlessforu/vpn/ui/SubscriptionFilterState.smali", r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterState;
.super Ljava/lang/Object;
.field private static selected:I
.method static constructor <clinit>()V
    .locals 1
    const/4 v0, 0x3
    sput v0, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->selected:I
    return-void
.end method
.method public static getSelected()I
    .locals 1
    sget v0, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->selected:I
    return v0
.end method
.method public static setSelected(I)V
    .locals 0
    sput p0, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->selected:I
    return-void
.end method
.method public static label(I)Ljava/lang/String;
    .locals 1
    const/4 v0, 0x1
    if-ne p0, v0, :check_whitelist
    const-string v0, "Только ЧС"
    return-object v0
    :check_whitelist
    const/4 v0, 0x2
    if-ne p0, v0, :both
    const-string v0, "Только БС"
    return-object v0
    :both
    const-string v0, "ЧС + БС"
    return-object v0
.end method
""")

write("com/vlessforu/vpn/ui/SubscriptionFilterCycleAction.smali", r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final state:Landroidx/compose/runtime/MutableState;
.method public constructor <init>(Landroidx/compose/runtime/MutableState;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;->state:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public final invoke()Ljava/lang/Object;
    .locals 4
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;->state:Landroidx/compose/runtime/MutableState;
    invoke-interface {v0}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/Integer;
    invoke-virtual {v1}, Ljava/lang/Integer;->intValue()I
    move-result v1
    const/4 v2, 0x3
    if-ne v1, v2, :not_both
    const/4 v1, 0x1
    goto :store_mode
    :not_both
    const/4 v2, 0x1
    if-ne v1, v2, :not_blacklist
    const/4 v1, 0x2
    goto :store_mode
    :not_blacklist
    const/4 v1, 0x3
    :store_mode
    invoke-static {v1}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v2
    invoke-interface {v0, v2}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    invoke-static {v1}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->setSelected(I)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""")

write("com/vlessforu/vpn/ui/SubscriptionFilterUi.smali", r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterUi;
.super Ljava/lang/Object;
.method public static show(Landroidx/compose/runtime/MutableState;Landroidx/compose/runtime/GapComposer;)V
    .locals 7
    invoke-interface {p0}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Integer;
    invoke-virtual {v0}, Ljava/lang/Integer;->intValue()I
    move-result v0
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->setSelected(I)V
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->label(I)Ljava/lang/String;
    move-result-object v0
    const-string v1, "Куда добавить: "
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v2, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    const-string v1, "Выбрать: ЧС, БС или оба режима"
    new-instance v2, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;
    invoke-direct {v2, p0}, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;-><init>(Landroidx/compose/runtime/MutableState;)V
    const/4 v3, 0x1
    move-object v4, p1
    const/4 v5, 0x0
    const/4 v6, 0x0
    invoke-static/range {v0 .. v6}, Lcom/vlessforu/vpn/ui/components/AsciiFieldKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V
    return-void
.end method
""")

write("com/vlessforu/vpn/data/SubscriptionFilterStore.smali", r""".class public final Lcom/vlessforu/vpn/data/SubscriptionFilterStore;
.super Ljava/lang/Object;
.method public static savePending(Lcom/vlessforu/vpn/data/Subscription;)V
    .locals 1
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->getSelected()I
    move-result v0
    invoke-static {p0, v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->saveIfAbsent(Lcom/vlessforu/vpn/data/Subscription;I)V
    return-void
.end method
.method public static saveIfAbsent(Lcom/vlessforu/vpn/data/Subscription;I)V
    .locals 5
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "sub_scenario_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v2
    const/4 v3, -0x1
    invoke-virtual {v2, v1, v3}, Lcom/tencent/mmkv/MMKV;->decodeInt(Ljava/lang/String;I)I
    move-result v3
    const/4 v4, -0x1
    if-ne v3, v4, :rebuild
    invoke-virtual {v2, v1, p1}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;I)Z
    :rebuild
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    return-void
.end method
.method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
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
    if-ne v3, v1, :check_mode
    const/4 v0, 0x1
    return v0
    :check_mode
    const-string v1, "cached_is_whitelist_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v4
    const/4 v1, 0x2
    if-ne v3, v1, :blacklist
    return v4
    :blacklist
    const/4 v1, 0x1
    if-ne v3, v1, :include
    if-nez v4, :exclude
    :include
    const/4 v0, 0x1
    return v0
    :exclude
    const/4 v0, 0x0
    return v0
.end method
""")

# Pool identity: each source receives a namespaced profile ID; pings map back to source IDs.
write("com/vlessforu/vpn/data/SubscriptionPoolProfile.smali", r""".class public final Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;
.super Ljava/lang/Object;
.method public static poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    .locals 3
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
    :pool_ping_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :pool_ping_done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {p2, v2}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v3
    invoke-interface {p0, v3}, Ljava/util/Map;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v4
    if-eqz v4, :pool_ping_loop
    invoke-virtual {v2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v3
    invoke-interface {v0, v3, v4}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :pool_ping_loop
    :pool_ping_done
    return-object v0
.end method
""")

# ServerRepository: source enumeration, merged scan pool, ping fan-out and source-local lookup.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
if "loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;" in s:
    raise SystemExit("Unexpected legacy loadServers(Subscription) signature")
source_methods = r""".method public static getAllSourceSubscriptions()Ljava/util/List;
    .locals 8
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V

    # User subscriptions are scanned first. Keep builtin out of these collections
    # because it is the final fallback source and may also appear in _subscriptions.
    sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/util/List;
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :pool_sources_published_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :pool_sources_custom_start
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v4
    if-eqz v4, :pool_sources_published_builtin_check
    goto :pool_sources_published_loop
    :pool_sources_published_builtin_check
    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v4
    const-string v5, "builtin"
    invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v5
    if-eqz v5, :pool_sources_published_add
    goto :pool_sources_published_loop
    :pool_sources_published_add
    invoke-interface {v0, v4, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :pool_sources_published_loop

    :pool_sources_custom_start
    sget-object v1, Lcom/vlessforu/vpn/data/SubscriptionStore;->_custom:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/util/List;
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :pool_sources_custom_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :pool_sources_builtin_last
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v4
    if-eqz v4, :pool_sources_custom_builtin_check
    goto :pool_sources_custom_loop
    :pool_sources_custom_builtin_check
    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v4
    const-string v5, "builtin"
    invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v5
    if-eqz v5, :pool_sources_custom_add
    goto :pool_sources_custom_loop
    :pool_sources_custom_add
    invoke-interface {v0, v4, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :pool_sources_custom_loop

    # Builtin is deliberately appended last: it remains the final fallback after
    # direct/user subscription paths. Local tunnels never enter this shared pool.
    :pool_sources_builtin_last
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v1
    invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v2
    invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    new-instance v1, Ljava/util/ArrayList;
    invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
    move-result-object v2
    invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    return-object v1
.end method
.method public static getAllSubscriptionServers()Ljava/util/List;
    .locals 12
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v1
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2
    :pool_sub_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :pool_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v4
    if-eqz v4, :pool_sub_loop
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v4
    if-eqz v4, :pool_sub_loop
    sget-object v4, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v3, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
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
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v7
    invoke-interface {v0, v7}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v8
    if-nez v8, :pool_server_loop
    invoke-static {v6, v7}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
    move-result-object v6
    invoke-interface {v0, v7, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :pool_server_loop
    :pool_done
    new-instance v1, Ljava/util/ArrayList;
    invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
    move-result-object v2
    invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    return-object v1
.end method
.method public static rebuildScanPool()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object v1
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
    const/4 v2, 0x0
    invoke-virtual {v0, v2, v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    return-void
.end method
.method public static updatePingsAllSubscriptions(Ljava/util/Map;Z)V
    .locals 12
    invoke-static {}, Ljava/lang/System;->currentTimeMillis()J
    move-result-wide v8
    move v6, p1
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :pool_ping_sub_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :pool_ping_sub_done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    sget-object v3, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v2, v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v3
    invoke-static {p0, v3, v2}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;
    move-result-object v4
    invoke-interface {v4}, Ljava/util/Map;->isEmpty()Z
    move-result v5
    if-eqz v5, :pool_ping_apply
    goto :pool_ping_sub_loop
    :pool_ping_apply
    new-instance v5, Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-direct {v5, v3}, Lkotlinx/coroutines/flow/StateFlowImpl;-><init>(Ljava/lang/Object;)V
    move-object v7, v4
    move-object v10, v5
    move-object v11, v2
    invoke-static/range {v6 .. v11}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePings$lambda$0$update(ZLjava/util/Map;JLkotlinx/coroutines/flow/StateFlowImpl;Lcom/vlessforu/vpn/data/Subscription;)V
    goto :pool_ping_sub_loop
    :pool_ping_sub_done
    # Rebuild the display/scan pool from each source's own persisted cache.
    # Never pass the merged list to updatePings$lambda with the active source:
    # that historical mistake copied every subscription into My Tunnels.
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    return-void
.end method
"""
for sig in (".method public static getAllSourceSubscriptions()Ljava/util/List;",
            ".method public static getAllSubscriptionServers()Ljava/util/List;",
            ".method public static rebuildScanPool()V",
            ".method public static updatePingsAllSubscriptions(Ljava/util/Map;Z)V"):
    if sig in s:
        s = method_replace(s, sig, source_methods[source_methods.index(sig):source_methods.index(".end method", source_methods.index(sig)) + len(".end method")])
    else:
        s += "\n" + source_methods[source_methods.index(sig):source_methods.index(".end method", source_methods.index(sig)) + len(".end method")] + "\n"

# Replace getUsable source aggregation only indirectly via _servers; loadActive now rebuilds that StateFlow.
# Keep local tunnels in _own, and rebuild the subscription pool after the original active-source bookkeeping.
load_sig = ".method public static loadActive()V"
a = s.find(load_sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("loadActive method not found")
load_body = s[a:b]
if "ServerRepository;->rebuildScanPool()V" not in load_body:
    if load_body.count("    return-void") != 1:
        raise SystemExit("loadActive return anchor ambiguous")
    load_body = load_body.replace("    return-void", "    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V\n    return-void", 1)
    s = s[:a] + load_body + s[b:]

# Refresh the merged scan pool after any subscription refresh, including a non-active source.
fetch_sig = ".method public static fetchAndStore("
fa = s.find(fetch_sig)
fb = s.find(".end method", fa)
if fa < 0 or fb < 0:
    raise SystemExit("fetchAndStore method not found")
fetch_body = s[fa:fb]
fetch_anchor = "    :cond_2e\n    monitor-exit v2"
if "ServerRepository;->rebuildScanPool()V" not in fetch_body:
    if fetch_body.count(fetch_anchor) != 1:
        raise SystemExit("fetchAndStore post-refresh anchor changed")
    fetch_body = fetch_body.replace(
        fetch_anchor,
        "    :cond_2e\n    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V\n    monitor-exit v2",
        1
    )
    s = s[:fa] + fetch_body + s[fb:]

# Rebuild category-filtered sources immediately when the app switches BLACKLIST/WHITELIST.
np_path, np = read("com/vlessforu/vpn/net/NetworkProbe.smali")
apply_sig = ".method public static applyMode(Ljava/lang/String;Z)V"
na = np.find(apply_sig)
nb = np.find(".end method", na)
if na < 0 or nb < 0:
    raise SystemExit("NetworkProbe.applyMode method not found")
apply_body = np[na:nb]
if "ServerRepository;->rebuildScanPool()V" not in apply_body:
    if apply_body.count("    return-void") != 1:
        raise SystemExit("NetworkProbe.applyMode return anchor changed")
    apply_body = apply_body.replace(
        "    return-void",
        "    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V\n    return-void",
        1
    )
    np = np[:na] + apply_body + np[nb:]
    np_path.write_text(np, encoding="utf-8")

# serversOf(activeId) must now return that source's own persisted list, not the merged _servers pool.
servers_of = r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 4
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {p0, v1}, Ljava/lang/Object;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :check_local
    sget-object v1, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0
    :check_local
    const-string v1, "local"
    invoke-virtual {p0, v1}, Ljava/lang/Object;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :check_custom
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0
    :check_custom
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-eqz v0, :empty
    sget-object v1, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0
    :empty
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
s = method_replace(s, ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;", servers_of)

update_pings = r""".method public static updatePings(Ljava/util/Map;Z)V
    .locals 10
    invoke-interface {p0}, Ljava/util/Map;->isEmpty()Z
    move-result v0
    if-nez v0, :done
    invoke-static {p0, p1}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;Z)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v9
    sget-object v8, Lcom/vlessforu/vpn/data/ServerRepository;->_own:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-static {}, Ljava/lang/System;->currentTimeMillis()J
    move-result-wide v6
    move v4, p1
    move-object v5, p0
    invoke-static/range {v4 .. v9}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePings$lambda$0$update(ZLjava/util/Map;JLkotlinx/coroutines/flow/StateFlowImpl;Lcom/vlessforu/vpn/data/Subscription;)V
    :done
    return-void
.end method"""
s = method_replace(s, ".method public static updatePings(Ljava/util/Map;Z)V", update_pings)
write("com/vlessforu/vpn/data/ServerRepository.smali", s)

# ---------- UI wiring ----------
p, ui = read("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
row_call = "    invoke-static/range {v2 .. v10}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
row_tail = row_call + "\n\n    .line 492\n    .line 493\n    .line 494\n    move-object v6, v9"
if "SubscriptionScanToggleUi;->show" not in ui:
    if ui.count(row_tail) != 1:
        raise SystemExit("2.2.0 subscription row insertion anchor changed")
    ui = ui.replace(row_tail, row_tail + "\n    invoke-static {v2, v6}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V", 1)

picker_anchor = """    :goto_b
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
picker_insert = """    :goto_b
    if-eqz v4, :subscription_filter_picker_skip
    const v2, 0x6f1b3a21
    invoke-virtual {v6, v2}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {v6}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v3
    sget-object v2, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v3, v2, :subscription_filter_state_ready
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->getSelected()I
    move-result v2
    invoke-static {v2}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v2
    invoke-static {v2}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v3
    invoke-virtual {v6, v3}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :subscription_filter_state_ready
    check-cast v3, Landroidx/compose/runtime/MutableState;
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/ui/SubscriptionFilterUi;->show(Landroidx/compose/runtime/MutableState;Landroidx/compose/runtime/GapComposer;)V
    const/4 v2, 0x0
    invoke-virtual {v6, v2}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    :subscription_filter_picker_skip
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
if "subscription_filter_picker_skip" not in ui:
    if ui.count(picker_anchor) != 1:
        raise SystemExit("2.2.0 add-form destination picker anchor changed")
    ui = ui.replace(picker_anchor, picker_insert, 1)
write("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali", ui)

# Persist selected mode only when the source has no previous assignment (duplicate URLs keep their mode).
p, add = read("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
add_anchor = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;

    .line 318"""
add_insert = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v4}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->savePending(Lcom/vlessforu/vpn/data/Subscription;)V

    .line 318"""
if "SubscriptionFilterStore;->savePending" not in add:
    if add.count(add_anchor) != 1:
        raise SystemExit("2.2.0 successful add-subscription result anchor changed")
    add = add.replace(add_anchor, add_insert, 1)
write("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali", add)

# ---------- Fail-closed postflight ----------
repo_text = find("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
assert ".method public static getAllSourceSubscriptions()Ljava/util/List;" in repo_text
assert ".method public static getAllSubscriptionServers()Ljava/util/List;" in repo_text
assert ".method public static rebuildScanPool()V" in repo_text
assert "loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;" in repo_text
assert "loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;" not in repo_text
load_a = repo_text.index(".method public static loadActive()V")
load_b = repo_text.index(".end method", load_a)
assert "ServerRepository;->rebuildScanPool()V" in repo_text[load_a:load_b]
fetch_a = repo_text.index(".method public static fetchAndStore(")
fetch_b = repo_text.index(".end method", fetch_a)
assert "ServerRepository;->rebuildScanPool()V" in repo_text[fetch_a:fetch_b]
np_text = find("com/vlessforu/vpn/net/NetworkProbe.smali").read_text(encoding="utf-8")
mode_a = np_text.index(".method public static applyMode(Ljava/lang/String;Z)V")
mode_b = np_text.index(".end method", mode_a)
assert "ServerRepository;->rebuildScanPool()V" in np_text[mode_a:mode_b]
pool_a = repo_text.index(".method public static getAllSubscriptionServers()Ljava/util/List;")
pool_b = repo_text.index(".end method", pool_a)
pool = repo_text[pool_a:pool_b]
assert "SubscriptionScanStore;->isEnabled" in pool
assert "SubscriptionFilterStore;->shouldInclude" in pool
assert "SubscriptionPoolProfile;->copyWithPoolId" in pool
assert "loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;" in pool
assert "WarpProfile;" not in pool
pings_a = repo_text.index(".method public static updatePingsAllSubscriptions(Ljava/util/Map;Z)V")
pings_b = repo_text.index(".end method", pings_a)
assert "updatePings$lambda$0$update" in repo_text[pings_a:pings_b]
sources_a = repo_text.index(".method public static getAllSourceSubscriptions()Ljava/util/List;")
sources_b = repo_text.index(".end method", sources_a)
sources_body = repo_text[sources_a:sources_b]
assert sources_body.index("SubscriptionStore;->_subscriptions") < sources_body.index("SubscriptionStore;->_custom")
assert sources_body.rindex("SubscriptionStore;->builtin()") > sources_body.index("SubscriptionStore;->_custom")
assert 'const-string v5, "builtin"' in sources_body
assert "Subscription;->isLocal()Z" in sources_body
ping_body = repo_text[pings_a:pings_b]
assert "ServerRepository;->rebuildScanPool()V" in ping_body
assert "SubscriptionStore;->getActive()" not in ping_body
assert "ServerRepository;->_servers" not in ping_body
assert "SubscriptionPoolProfile;->mapPingsForSubscription" in ping_body
assert ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;" in repo_text
assert "SubscriptionFilterUi;->show" in find("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "SubscriptionScanToggleUi;->show" in find("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterStore;->savePending" in find("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali").read_text(encoding="utf-8")
assert "RadioButton" in find("com/vlessforu/vpn/ui/components/ModeBarKt.smali").read_text(encoding="utf-8")
assert "WarpProfile;" not in repo_text
print("STAGE5_6_V22_OK: per-source scan switches + namespaced merged pool + per-source ping persistence + add-form ЧС/БС/both assignment")
