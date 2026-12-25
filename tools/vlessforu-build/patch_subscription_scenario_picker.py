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
write(find_smali("com/vlessforu/vpn/ui/SubscriptionFilterState.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterState;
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

write(find_smali("com/vlessforu/vpn/ui/SubscriptionFilterCycleAction.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;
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

write(find_smali("com/vlessforu/vpn/ui/SubscriptionFilterUi.smali"), r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionFilterUi;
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
    const-string v1, "Куда определять: "
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v2, v0}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    const-string v1, "Нажми, чтобы изменить режим ЧС / БС"
    new-instance v2, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;
    invoke-direct {v2, p0}, Lcom/vlessforu/vpn/ui/SubscriptionFilterCycleAction;-><init>(Landroidx/compose/runtime/MutableState;)V
    const/4 v3, 0x0
    move-object v4, p1
    const/4 v5, 0x0
    const/4 v6, 0x0
    invoke-static/range {v0 .. v6}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V
    return-void
.end method
""")

write(find_smali("com/vlessforu/vpn/data/SubscriptionFilterStore.smali"), r""".class public final Lcom/vlessforu/vpn/data/SubscriptionFilterStore;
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

.method public static setMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method

.method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 8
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

    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v4

    const-string v5, "auto"
    invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :check_both
    const/4 v0, 0x1
    return v0

    :check_both
    const-string v5, "both"
    invoke-virtual {v5, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :check_filter_mode
    const/4 v0, 0x1
    return v0

    :check_filter_mode
    const-string v5, "whitelist"
    invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :check_blacklist_mode
    const-string v5, "whitelist"
    goto :compare_assignment

    :check_blacklist_mode
    const-string v5, "blacklist"
    invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :legacy_mode
    const-string v5, "blacklist"
    goto :compare_assignment

    :legacy_mode
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "cached_is_whitelist_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    if-eqz v0, :legacy_blacklist
    const-string v5, "whitelist"
    goto :compare_assignment
    :legacy_blacklist
    const-string v5, "blacklist"

    :compare_assignment
    invoke-virtual {v5, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    return v0
.end method
"""))

# Insert the selector in the actual subscription-add form, immediately before Add & Enable.
p = find_smali("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
s = p.read_text(encoding="utf-8")
anchor = """    :goto_b
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
insert = """    :goto_b
    if-eqz v4, :subscription_filter_picker_skip
    const v2, 0x6f1b3a21
    invoke-virtual {v12, v2}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {v12}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v3
    sget-object v2, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v3, v2, :subscription_filter_state_ready
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->getSelected()I
    move-result v2
    invoke-static {v2}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v2
    invoke-static {v2}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v3
    invoke-virtual {v12, v3}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :subscription_filter_state_ready
    check-cast v3, Landroidx/compose/runtime/MutableState;
    invoke-static {v3, v12}, Lcom/vlessforu/vpn/ui/SubscriptionFilterUi;->show(Landroidx/compose/runtime/MutableState;Landroidx/compose/runtime/GapComposer;)V
    const/4 v2, 0x0
    invoke-virtual {v12, v2}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    :subscription_filter_picker_skip
    invoke-static/range {p1 .. p1}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;"""
if "subscription_filter_picker_skip" not in s:
    if anchor not in s:
        raise SystemExit("Add & Enable insertion point not found in subscription form")
    p.write_text(s.replace(anchor, insert, 1), encoding="utf-8")

# Persist the chosen destination after a subscription is successfully created.
p = find_smali("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
s = p.read_text(encoding="utf-8")
anchor = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;

    .line 289"""
insert = """    check-cast v4, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionFilterState;->getSelected()I
    move-result v10
    invoke-static {v4, v10}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->save(Lcom/vlessforu/vpn/data/Subscription;I)V

    .line 289"""
if "SubscriptionFilterStore;->save" not in s:
    if anchor not in s:
        raise SystemExit("Successful subscription-add callback anchor not found")
    p.write_text(s.replace(anchor, insert, 1), encoding="utf-8")

# Apply the subscription destination filter in the final real-source pool.
p = find_smali("com/vlessforu/vpn/data/ServerRepository.smali")
s = p.read_text(encoding="utf-8")
sig = ".method public static getAllSubscriptionServers()Ljava/util/List;"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("Final getAllSubscriptionServers method missing")
body = s[a:b]
call = "SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z"
if call not in body:
    anchor = """    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v9
    if-eqz v9, :scan_sources_loop"""
    insert = anchor + """
    # Auto includes every enabled source. ЧС/БС include only assigned sources.
    # WARP mode bypasses subscription categories and is filtered by profile type below.
    if-nez v8, :source_filter_mode_pass
    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v9
    if-eqz v9, :scan_sources_loop
    :source_filter_mode_pass"""
    if body.count(anchor) != 1:
        raise SystemExit("Final source-pool filter insertion point changed")
    body = body.replace(anchor, insert, 1)
    s = s[:a] + body + s[b:]
    p.write_text(s, encoding="utf-8")

ui_text = find_smali("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterUi;->show" in ui_text
assert "subscription_filter_picker_skip" in ui_text
add_text = find_smali("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterStore;->save" in add_text
repo_text = find_smali("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
a = repo_text.find(sig); b = repo_text.find(".end method", a); pool = repo_text[a:b]
assert pool.count(call) == 1
assert pool.index(call) < pool.index("ServerRepository;->loadServers")
assert "WarpProfile;->isWarp" in pool
print("Subscription destination picker restored after legacy cleanup; final scan pool now applies source assignment.")

ui_text = find_smali("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterUi;->show" in ui_text
assert "subscription_filter_picker_skip" in ui_text
assert "Куда определять: " not in ui_text  # label is generated in helper
add_text = find_smali("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterStore;->save" in add_text
repo_text = find_smali("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
assert "SubscriptionFilterStore;->shouldInclude" in repo_text
print("Subscription destination selector inserted in the Add Subscription form; ЧС/БС assignment is persisted and applied to the combined scan pool.")

# Add scan-pool diagnostics to the in-app developer report, not only Android logcat.
def method_region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Diagnostic method not found: " + signature)
    return a, b, src[a:b]

# A) Report every source excluded by the ЧС/БС assignment, every loaded source,
# and the final deduplicated pool. AppLog is included in the exported developer report.
repo_path = find_smali("com/vlessforu/vpn/data/ServerRepository.smali")
repo_text = repo_path.read_text(encoding="utf-8")
sig = ".method public static getAllSubscriptionServers()Ljava/util/List;"
ra, rb, body = method_region(repo_text, sig)

skip_anchor = """ invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
 move-result v9
 if-eqz v9, :warp_all_subs"""
skip_patch = """ invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z
 move-result v9
 if-nez v9, :vfu_scenario_included
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v10
 new-instance v11, Ljava/lang/StringBuilder;
 const-string v12, "SCENARIO_SKIP source="
 invoke-direct {v11, v12}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
 invoke-virtual {v11, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 move-result-object v11
 invoke-virtual {v11}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v12
 const/4 v10, 0x4
 const-string v11, "VFU-SCAN"
 const/4 v13, 0x0
 invoke-static {v10, v11, v12, v13}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V
 goto :warp_all_subs
 :vfu_scenario_included"""
if "VFU-SCAN-LEDGER" not in body:
    if skip_anchor not in body:
        raise SystemExit("Scenario include/skip anchor changed")
    body = body.replace(skip_anchor, skip_patch, 1)
    # Mirror the per-source and TOTAL diagnostics into AppLog, which is what the
    # developer report exports. Retain the Android Log line for live logcat.
    android_line = " invoke-static {v12, v13}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I"
    app_log_line = android_line + """
 const/4 v10, 0x4
 const-string v11, "VFU-SCAN"
 move-object v12, v13
 const/4 v13, 0x0
 invoke-static {v10, v11, v12, v13}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V"""
    if body.count(android_line) != 2:
        raise SystemExit("Expected both per-source and TOTAL Android log lines")
    body = body.replace(android_line, app_log_line)
    body = body.replace(
        ".method public static getAllSubscriptionServers()Ljava/util/List;",
        ".method public static getAllSubscriptionServers()Ljava/util/List;\n    # VFU-SCAN-LEDGER",
        1
    )
    repo_text = repo_text[:ra] + body + repo_text[rb:]
    repo_path.write_text(repo_text, encoding="utf-8")

# B) Report the count before and after the per-subscription country exclusion filter,
# together with active source and aggregate-mode state.
vm_path = find_smali("com/vlessforu/vpn/ui/MainViewModel.smali")
vm_text = vm_path.read_text(encoding="utf-8")
sig = ".method public final testPingAll()V"
va, vb, body = method_region(vm_text, sig)
if "VFU-SCAN-LEDGER" not in body:
    body = body.replace(".locals 4", ".locals 10", 1)
    filter_anchor = """    check-cast v1, Ljava/util/Set;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0"""
    filter_patch = """    check-cast v1, Ljava/util/Set;
    invoke-interface {v0}, Ljava/util/List;->size()I
    move-result v4
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->size()I
    move-result v5
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v6
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v7
    invoke-virtual {v7}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v7
    new-instance v8, Ljava/lang/StringBuilder;
    const-string v9, "SCAN_INPUT raw="
    invoke-direct {v8, v9}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v8, v4}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    move-result-object v8
    const-string v9, " after_country_filter="
    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v8
    invoke-virtual {v8, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    move-result-object v8
    const-string v9, " all_sources="
    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v8
    invoke-virtual {v8, v6}, Ljava/lang/StringBuilder;->append(Z)Ljava/lang/StringBuilder;
    move-result-object v8
    const-string v9, " active="
    invoke-virtual {v8, v9}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v8
    invoke-virtual {v8, v7}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v8
    invoke-virtual {v8}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v8
    const/4 v6, 0x4
    const-string v7, "VFU-SCAN"
    const/4 v9, 0x0
    invoke-static {v6, v7, v8, v9}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V"""
    if filter_anchor not in body:
        raise SystemExit("testPingAll country-filter instrumentation anchor changed")
    body = body.replace(filter_anchor, filter_patch, 1)
    body = body.replace(
        ".method public final testPingAll()V",
        ".method public final testPingAll()V\n    # VFU-SCAN-LEDGER",
        1
    )
    vm_text = vm_text[:va] + body + vm_text[vb:]
    vm_path.write_text(vm_text, encoding="utf-8")

# Guardrail: the ledger must be part of the actual exported AppLog stream.
repo_text = repo_path.read_text(encoding="utf-8")
_, _, aggregate_method = method_region(repo_text, ".method public static getAllSubscriptionServers()Ljava/util/List;")
assert "SCENARIO_SKIP source=" in aggregate_method
assert aggregate_method.count("AppLog;->log") >= 2
vm_text = vm_path.read_text(encoding="utf-8")
_, _, ping_method = method_region(vm_text, ".method public final testPingAll()V")
assert "SCAN_INPUT raw=" in ping_method and "after_country_filter=" in ping_method
assert "AppLog;->log" in ping_method
print("VFU-SCAN ledger added to the developer report: per-source include/skip counts, merged total, and scan input before/after country filtering.")

