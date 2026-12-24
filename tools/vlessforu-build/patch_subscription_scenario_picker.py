#!/usr/bin/env python3
"""Add an in-form subscription destination selector and persist per-source mode."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find_smali(rel):
    found = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(found) == 1:
        return found[0]
    if not found:
        p = smali_dirs[0] / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    raise SystemExit(f"Expected one {rel}, found: {[str(p) for p in found]}")

def write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")

# 1=blacklist, 2=whitelist, 3=both.
write(find_smali("com/vlessforu/vpn/ui/SubscriptionScenarioState.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;
.super Ljava/lang/Object;
.field private static selected:I
.method static constructor <clinit>()V
    .locals 1
    const/4 v0, 0x3
    sput v0, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->selected:I
    return-void
.end method
.method public static getSelected()I
    .locals 1
    sget v0, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->selected:I
    return v0
.end method
.method public static setSelected(I)V
    .locals 0
    sput p0, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->selected:I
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

write(find_smali("com/vlessforu/vpn/ui/SubscriptionScenarioCycleAction.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScenarioCycleAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final state:Landroidx/compose/runtime/MutableState;
.method public constructor <init>(Landroidx/compose/runtime/MutableState;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScenarioCycleAction;->state:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public final invoke()Ljava/lang/Object;
    .locals 4
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/SubscriptionScenarioCycleAction;->state:Landroidx/compose/runtime/MutableState;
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
    invoke-static {v1}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->setSelected(I)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""")

write(find_smali("com/vlessforu/vpn/ui/SubscriptionScenarioUi.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScenarioUi;
.super Ljava/lang/Object;
.method public static show(Landroidx/compose/runtime/MutableState;Landroidx/compose/runtime/GapComposer;)V
    .locals 7
    invoke-interface {p0}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Integer;
    invoke-virtual {v0}, Ljava/lang/Integer;->intValue()I
    move-result v0
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->setSelected(I)V
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->label(I)Ljava/lang/String;
    move-result-object v0
    const-string v1, "Куда определять: "
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v2, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    const-string v1, "Нажми, чтобы изменить режим ЧС / БС"
    new-instance v2, Lcom/vlessforu/vpn/ui/SubscriptionScenarioCycleAction;
    invoke-direct {v2, p0}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioCycleAction;-><init>(Landroidx/compose/runtime/MutableState;)V
    const/4 v3, 0x0
    move-object v4, p1
    const/4 v5, 0x0
    const/4 v6, 0x0
    invoke-static/range {v0 .. v6}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V
    return-void
.end method
""")

write(find_smali("com/vlessforu/vpn/data/SubscriptionScenarioStore.smali"), r""".class public final Lcom/vlessforu/vpn/data/SubscriptionScenarioStore;
.super Ljava/lang/Object;
.method public static save(Lcom/vlessforu/vpn/data/Subscription;I)V
    .locals 4
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "sub_scenario_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    const/4 v2, 0x1
    if-ne p1, v2, :save_whitelist
    const-string v2, "blacklist"
    goto :save_value
    :save_whitelist
    const/4 v2, 0x2
    if-ne p1, v2, :save_both
    const-string v2, "whitelist"
    goto :save_value
    :save_both
    const-string v2, "both"
    :save_value
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method
.method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 6
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "sub_scenario_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v2, "both"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v3
    const-string v4, "both"
    invoke-virtual {v4, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v5
    if-eqz v5, :check_active_mode
    const/4 v0, 0x1
    return v0
    :check_active_mode
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "cached_is_whitelist_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    if-eqz v0, :active_blacklist
    const-string v4, "whitelist"
    goto :compare_mode
    :active_blacklist
    const-string v4, "blacklist"
    :compare_mode
    invoke-virtual {v4, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    return v0
.end method
""")

# Insert the selector in the actual subscription-add form, immediately before Add & Enable.
p = find_smali("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
s = p.read_text(encoding="utf-8")
anchor = """    :goto_b
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
insert = """    :goto_b
    if-eqz v4, :subscription_scenario_picker_skip
    const v30, 0x6f1b3a21
    invoke-virtual {v12, v30}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {v12}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v30
    sget-object v31, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v30, v31, :subscription_scenario_state_ready
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->getSelected()I
    move-result v32
    invoke-static {v32}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v32
    invoke-static {v32}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v30
    invoke-virtual {v12, v30}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :subscription_scenario_state_ready
    check-cast v30, Landroidx/compose/runtime/MutableState;
    invoke-static {v30, v12}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioUi;->show(Landroidx/compose/runtime/MutableState;Landroidx/compose/runtime/GapComposer;)V
    const/4 v30, 0x0
    invoke-virtual {v12, v30}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    :subscription_scenario_picker_skip
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
if "subscription_scenario_picker_skip" not in s:
    if anchor not in s:
        raise SystemExit("Add & Enable insertion point not found in subscription form")
    p.write_text(s.replace(anchor, insert, 1), encoding="utf-8")

# Persist the chosen destination after a subscription is successfully created.
p = find_smali("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
s = p.read_text(encoding="utf-8")
anchor = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;

    .line 289"""
insert = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->getSelected()I
    move-result v10
    invoke-static {v4, v10}, Lcom/vlessforu/vpn/data/SubscriptionScenarioStore;->save(Lcom/vlessforu/vpn/data/Subscription;I)V

    .line 289"""
if "SubscriptionScenarioStore;->save" not in s:
    if anchor not in s:
        raise SystemExit("Successful subscription-add callback anchor not found")
    p.write_text(s.replace(anchor, insert, 1), encoding="utf-8")

# Filter the combined source pool by current ЧС/БС mode; absent assignment means both.
p = find_smali("com/vlessforu/vpn/data/ServerRepository.smali")
s = p.read_text(encoding="utf-8")
anchor = """ check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"""
insert = """ check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScenarioStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
 move-result v9
 if-eqz v9, :warp_all_subs
 invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"""
if "SubscriptionScenarioStore;->shouldInclude" not in s:
    if anchor not in s:
        raise SystemExit("Aggregate subscription scan loop anchor not found")
    p.write_text(s.replace(anchor, insert, 1), encoding="utf-8")

ui_text = find_smali("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "SubscriptionScenarioUi;->show" in ui_text
assert "subscription_scenario_picker_skip" in ui_text
assert "Куда определять: " not in ui_text  # label is generated in helper
add_text = find_smali("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali").read_text(encoding="utf-8")
assert "SubscriptionScenarioStore;->save" in add_text
repo_text = find_smali("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
assert "SubscriptionScenarioStore;->shouldInclude" in repo_text
print("Subscription destination selector inserted in the Add Subscription form; ЧС/БС assignment is persisted and applied to the combined scan pool.")
