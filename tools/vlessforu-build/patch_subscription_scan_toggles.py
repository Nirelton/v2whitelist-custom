#!/usr/bin/env python3
"""Replace the phantom aggregate subscription with persistent per-source scan toggles."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find_smali(rel: str) -> Path:
    matches = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one {rel}; found {[str(p) for p in matches]}")
    return matches[0]

def read(rel: str):
    p = find_smali(rel)
    return p, p.read_text(encoding="utf-8")

def write(p: Path, text: str):
    p.write_text(text, encoding="utf-8")

def method_region(src: str, signature: str):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + signature)
    return a, b, src[a:b]

def replace_method(src: str, signature: str, replacement: str) -> str:
    a, b, _ = method_region(src, signature)
    return src[:a] + replacement + src[b + len(".end method"):]

# 1. Durable source participation flags. Missing keys default to ON so every
# existing subscription is included immediately after upgrading.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
store = r""".class public final Lcom/vlessforu/vpn/data/SubscriptionScanStore;
.super Ljava/lang/Object;

.method public static isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 4
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "scan_source_enabled_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const/4 v2, 0x1
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    return v0
.end method

.method public static setEnabled(Lcom/vlessforu/vpn/data/Subscription;Z)V
    .locals 4
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "scan_source_enabled_"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    invoke-virtual {v0, v1, p1}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Z)Z
    return-void
.end method

.method public static toggle(Lcom/vlessforu/vpn/data/Subscription;)Z
    .locals 2
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v0
    xor-int/lit8 v0, v0, 0x1
    invoke-static {p0, v0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setEnabled(Lcom/vlessforu/vpn/data/Subscription;Z)V
    return v0
.end method

.method public static areAllEnabled()Z
    .locals 4
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :scan_all_enabled_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :scan_all_enabled_yes
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v2}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v3
    if-eqz v3, :scan_all_enabled_no
    goto :scan_all_enabled_loop
    :scan_all_enabled_yes
    const/4 v0, 0x1
    return v0
    :scan_all_enabled_no
    const/4 v0, 0x0
    return v0
.end method

.method public static setAllEnabled(Z)V
    .locals 6
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :scan_set_all_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :scan_set_all_done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    const-string v4, "scan_source_enabled_"
    invoke-virtual {v4, v3}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v4
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v5
    invoke-virtual {v5, v4, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Z)Z
    goto :scan_set_all_loop
    :scan_set_all_done
    return-void
.end method

.method public static toggleAll()Z
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->areAllEnabled()Z
    move-result v0
    xor-int/lit8 v1, v0, 0x1
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setAllEnabled(Z)V
    return v1
.end method
"""
store_path = root / "smali/com/vlessforu/vpn/data/SubscriptionScanStore.smali"
store_path.parent.mkdir(parents=True, exist_ok=True)
store_path.write_text(store, encoding="utf-8")

action = r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final source:Lcom/vlessforu/vpn/data/Subscription;
.field private final state:Landroidx/compose/runtime/MutableState;
.method public constructor <init>(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/MutableState;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;->source:Lcom/vlessforu/vpn/data/Subscription;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;->state:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    check-cast p1, Ljava/lang/Boolean;
    invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;->source:Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v1, v0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setEnabled(Lcom/vlessforu/vpn/data/Subscription;Z)V
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;->state:Landroidx/compose/runtime/MutableState;
    invoke-interface {v1, p1}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->refresh()V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
action_path = root / "smali/com/vlessforu/vpn/ui/SubscriptionScanToggleAction.smali"
action_path.write_text(action, encoding="utf-8")

master_action = r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanMasterAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final state:Landroidx/compose/runtime/MutableState;
.method public constructor <init>(Landroidx/compose/runtime/MutableState;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterAction;->state:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    check-cast p1, Ljava/lang/Boolean;
    invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setAllEnabled(Z)V
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterAction;->state:Landroidx/compose/runtime/MutableState;
    invoke-interface {v1, p1}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->refresh()V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
master_action_path = root / "smali/com/vlessforu/vpn/ui/SubscriptionScanMasterAction.smali"
master_action_path.write_text(master_action, encoding="utf-8")

toggle_ui = r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;
.super Ljava/lang/Object;

# Compact switch rendered as the trailing child of ServerCardKt.SubscriptionRow.
.method public static showCompact(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V
    .locals 10
    const v0, 0x53a1b20a
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {p1}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v1
    sget-object v0, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v1, v0, :scan_inline_state_ready
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v1
    invoke-static {v1}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-static {v1}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v1
    invoke-virtual {p1, v1}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :scan_inline_state_ready
    check-cast v1, Landroidx/compose/runtime/MutableState;
    invoke-interface {v1}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Ljava/lang/Boolean;
    invoke-virtual {v2}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v2
    new-instance v3, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;
    invoke-direct {v3, p0, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleAction;-><init>(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/MutableState;)V
    const/4 v4, 0x0
    const/4 v5, 0x1
    const/4 v6, 0x0
    move-object v7, p1
    const/4 v8, 0x0
    const/16 v9, 0x6c
    invoke-static/range {v2 .. v9}, Landroidx/compose/material3/SwitchKt;->Switch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;ZLandroidx/compose/material3/SwitchColors;Landroidx/compose/runtime/GapComposer;II)V
    const/4 v0, 0x0
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    return-void
.end method
"""
toggle_ui_path = root / "smali/com/vlessforu/vpn/ui/SubscriptionScanToggleUi.smali"
toggle_ui_path.write_text(toggle_ui, encoding="utf-8")

master_ui = r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;
.super Ljava/lang/Object;
.field private static state:Landroidx/compose/runtime/MutableState;
.method public static bindState(Landroidx/compose/runtime/MutableState;)V
    .locals 0
    sput-object p0, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->state:Landroidx/compose/runtime/MutableState;
    return-void
.end method
.method public static refresh()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->areAllEnabled()Z
    move-result v0
    invoke-static {v0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    sget-object v2, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->state:Landroidx/compose/runtime/MutableState;
    if-eqz v2, :master_refresh_done
    invoke-interface {v2, v1}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    :master_refresh_done
    return-void
.end method
.method public static show(Landroidx/compose/runtime/GapComposer;)V
    .locals 10
    const v0, 0x53a1b208
    invoke-virtual {p0, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {p0}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v1
    sget-object v0, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v1, v0, :scan_master_state_ready
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->areAllEnabled()Z
    move-result v1
    invoke-static {v1}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-static {v1}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v1
    invoke-virtual {p0, v1}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :scan_master_state_ready
    check-cast v1, Landroidx/compose/runtime/MutableState;
    invoke-static {v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->bindState(Landroidx/compose/runtime/MutableState;)V
    invoke-static {}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->refresh()V
    invoke-interface {v1}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Ljava/lang/Boolean;
    invoke-virtual {v4}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v4
    const-string v2, "Участвовать во всех подписках"
    const-string v3, "Включает или выключает все источники для общего сканирования"
    new-instance v5, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterAction;
    invoke-direct {v5, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterAction;-><init>(Landroidx/compose/runtime/MutableState;)V
    const/4 v6, 0x1
    move-object v7, p0
    const/4 v8, 0x0
    const/4 v9, 0x0
    invoke-static/range {v2 .. v9}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V
    const/4 v0, 0x0
    invoke-virtual {p0, v0}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    return-void
.end method
"""
master_ui_path = root / "smali/com/vlessforu/vpn/ui/SubscriptionScanMasterUi.smali"
master_ui_path.write_text(master_ui, encoding="utf-8")

# 2. Remove the obsolete destination picker and attach the master switch to
# the actual generated Compose class. Its synthetic filename changes between
# upstream builds, so discover it by its composable call sites instead of name.
sheet_candidates = []
for smali_dir in smali_dirs:
    for candidate in smali_dir.rglob("*.smali"):
        data = candidate.read_text(encoding="utf-8", errors="replace")
        if "ServerCardKt;->SubscriptionRow(" in data and "ModeBarKt;->NavigationRow(" in data:
            sheet_candidates.append(candidate)
if not sheet_candidates:
    raise SystemExit("Compose subscriptions list containing SubscriptionRow and NavigationRow was not found")
sheet_path = sorted(sheet_candidates, key=lambda x: ("SubscriptionsSheet" not in x.name, str(x)))[0]
s = sheet_path.read_text(encoding="utf-8")

scenario_start = s.find("    if-eqz v4, :subscription_scenario_picker_skip")
if scenario_start >= 0:
    scenario_end = s.find("    :subscription_scenario_picker_skip", scenario_start)
    if scenario_end < 0:
        raise SystemExit("Scenario picker end label missing")
    scenario_end += len("    :subscription_scenario_picker_skip")
    s = s[:scenario_start] + s[scenario_end:]

# Remove legacy below-row calls from every class, including stale variants from
# an earlier development build, so each subscription gets exactly one switch.
legacy_show = re.compile(
    r"(?m)^\s*invoke-static \{[^}]+\}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->show\(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;\)V\s*\n?"
)
for smali_dir in smali_dirs:
    for candidate in smali_dir.rglob("*.smali"):
        data = candidate.read_text(encoding="utf-8", errors="replace")
        cleaned = legacy_show.sub("", data)
        if cleaned != data:
            candidate.write_text(cleaned, encoding="utf-8")

refresh_call = "    invoke-static/range {v5 .. v11}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow("
if "SubscriptionScanMasterUi;->show" not in s:
    at = s.find(refresh_call)
    if at < 0:
        raise SystemExit("Refresh-all NavigationRow not found in subscriptions list")
    line_end = s.find("\n", at)
    if line_end < 0:
        line_end = len(s)
    s = s[:line_end+1] + "    invoke-static {v12}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->show(Landroidx/compose/runtime/GapComposer;)V\n" + s[line_end+1:]
sheet_path.write_text(s, encoding="utf-8")

# Add the compact scan switch as the last child of the existing subscription Row.
# p0 is the subscription parameter; v7 is the Row's current Compose composer.
p, s = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
a0, b0, row_body = method_region(s, sig)
row_end = row_body.find(":goto_1e")
if row_end < 0:
    raise SystemExit("SubscriptionRow outer Row end label missing")
end_call = row_body.find("invoke-virtual {v7, v11}, Landroidx/compose/runtime/GapComposer;->end(Z)V", row_end)
if end_call < 0:
    raise SystemExit("SubscriptionRow outer Row end instruction missing")
if "SubscriptionScanToggleUi;->showCompact" not in row_body:
    row_insert = (
        "    move-object/from16 v2, p0\n"
        "    invoke-static {v2, v7}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->showCompact(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V\n    "
    )
    row_body = row_body[:end_call] + row_insert + row_body[end_call:]
    s = s[:a0] + row_body + s[b0:]
write(p, s)

# 3. Remove the phantom subscription from the sheet input.# 3. Remove the phantom subscription from the sheet input. The original source
# list remains untouched and activeSubscriptionId always stays a real source.
p, s = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final SubscriptionsSheet("
a, b, body = method_region(s, sig)
phantom = """    invoke-static/range {p1 .. p1}, Lcom/vlessforu/vpn/data/PhantomSubscription;->withAllServers(Ljava/util/List;)Ljava/util/List;
    move-result-object p1
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :phantom_subscription_not_active
    const-string p2, "__all_servers__"
    :phantom_subscription_not_active
"""
if phantom in body:
    body = body.replace(phantom, "", 1)
else:
    if "PhantomSubscription;->withAllServers" in body:
        raise SystemExit("Unexpected phantom row insertion layout")
s = s[:a] + body + s[b:]
write(p, s)

# 4. Remove the old add-form destination selector and its save callback.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
s = re.sub(
    r"\s*invoke-static \{\}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->getSelected\(\)I\s*\n\s*move-result v10\s*\n\s*invoke-static \{v4, v10\}, Lcom/vlessforu/vpn/data/SubscriptionScenarioStore;->save\(Lcom/vlessforu/vpn/data/Subscription;I\)V\s*",
    "\n",
    s,
)
write(p, s)

# 5. Replace the old source registry with the real persistent stores only.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
source_method = r""".method public static getAllSourceSubscriptions()Ljava/util/List;
    .locals 6
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V

    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v1
    invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v2
    invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v1
    invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v2
    invoke-interface {v0, v2, v1}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;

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
.end method
"""
s = replace_method(s, ".method public static getAllSourceSubscriptions()Ljava/util/List;", source_method)

# Build one pool from every enabled real source. The active subscription is not
# substituted, and no whitelist/blacklist scenario assignment can hide a source.
aggregate_method = r""".method public static getAllSubscriptionServers()Ljava/util/List;
    .locals 14
    new-instance v0, Ljava/util/LinkedHashMap;
    invoke-direct {v0}, Ljava/util/LinkedHashMap;-><init>()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v8
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v2

    :scan_sources_loop
    invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
    move-result v3
    if-eqz v3, :scan_sources_done
    invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v3
    check-cast v3, Lcom/vlessforu/vpn/data/Subscription;

    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v9
    if-eqz v9, :scan_sources_loop

    invoke-static {v3}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v4
    if-eqz v4, :scan_sources_loop

    invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v10
    invoke-interface {v4}, Ljava/util/List;->size()I
    move-result v11
    new-instance v12, Ljava/lang/StringBuilder;
    const-string v13, "source="
    invoke-direct {v12, v13}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v12, v10}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v12
    const-string v13, " enabled=true loaded="
    invoke-virtual {v12, v13}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v12
    invoke-virtual {v12, v11}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    move-result-object v12
    invoke-virtual {v12}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v13
    const/4 v10, 0x4
    const-string v11, "VFU-SCAN"
    const/4 v12, 0x0
    invoke-static {v10, v11, v13, v12}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V

    invoke-interface {v4}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v5
    :scan_source_servers_loop
    invoke-interface {v5}, Ljava/util/Iterator;->hasNext()Z
    move-result v6
    if-eqz v6, :scan_sources_loop
    invoke-interface {v5}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v6
    check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v7
    if-ne v7, v8, :scan_source_servers_loop
    invoke-static {v3, v6}, Lcom/vlessforu/vpn/data/WarpProfile;->poolId(Lcom/vlessforu/vpn/data/Subscription;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v7
    invoke-interface {v0, v7}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
    move-result v9
    if-nez v9, :scan_source_servers_loop
    invoke-static {v6, v7}, Lcom/vlessforu/vpn/data/WarpProfile;->copyWithPoolId(Lcom/vlessforu/vpn/core/ServerProfile;Ljava/lang/String;)Lcom/vlessforu/vpn/core/ServerProfile;
    move-result-object v6
    invoke-interface {v0, v7, v6}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    goto :scan_source_servers_loop

    :scan_sources_done
    new-instance v1, Ljava/util/ArrayList;
    invoke-interface {v0}, Ljava/util/Map;->values()Ljava/util/Collection;
    move-result-object v2
    invoke-direct {v1, v2}, Ljava/util/ArrayList;-><init>(Ljava/util/Collection;)V
    invoke-interface {v1}, Ljava/util/List;->size()I
    move-result v10
    new-instance v12, Ljava/lang/StringBuilder;
    const-string v13, "TOTAL_ENABLED="
    invoke-direct {v12, v13}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v12, v10}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;
    move-result-object v12
    invoke-virtual {v12}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v13
    const/4 v10, 0x4
    const-string v11, "VFU-SCAN"
    const/4 v12, 0x0
    invoke-static {v10, v11, v13, v12}, Lcom/vlessforu/vpn/diagnostics/AppLog;->log(ILjava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V
    return-object v1
.end method
"""
s = replace_method(s, ".method public static getAllSubscriptionServers()Ljava/util/List;", aggregate_method)

pool_method = r""".method public static rebuildScanPool()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object v1
    sget-object v0, Lcom/vlessforu/vpn/data/ServerRepository;->_servers:Lkotlinx/coroutines/flow/StateFlowImpl;
    const/4 v2, 0x0
    invoke-virtual {v0, v2, v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    return-void
.end method
"""
s = replace_method(s, ".method public static rebuildScanPool()V", pool_method)

# updatePingsAllSubscriptions now iterates all real sources (builtin/local/custom),
# so results are persisted back to each original subscription rather than a phantom.
ping_method = r""".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V
    .locals 4
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :update_all_source_ping_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :update_all_source_ping_done
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {p0, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V
    goto :update_all_source_ping_loop
    :update_all_source_ping_done
    return-void
.end method
"""
s = replace_method(s, ".method public static updatePingsAllSubscriptions(Ljava/util/Map;)V", ping_method)

# Remove the virtual-source fast path from ordinary profile loading.
sig = ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"
a, b, body = method_region(s, sig)
locals_at = body.find(".locals 40")
original_at = body.find(".line 1", locals_at)
if locals_at < 0 or original_at < 0:
    raise SystemExit("Original loadServers body boundary missing")
# The virtual branch target contains the same label text as the actual label.
# Cut at the first original line-number directive after the register declaration,
# not at a substring search for the label, otherwise a partial branch can survive
# and recursively send local sources back into the aggregate loader.
tail = body[original_at:]
s = s[:a] + sig + "\n    .locals 40\n" + tail + s[b:]
write(p, s)

# 6. SubscriptionStore returns only actual subscriptions. Replace both lookups
# explicitly instead of trimming old synthetic branches; migrate a persisted
# "__all_servers__" active ID back to builtin so no ghost row survives upgrade.
p, s = read("com/vlessforu/vpn/data/SubscriptionStore.smali")

get_method = r""".method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    .locals 3
    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Iterable;
    invoke-interface {v0}, Ljava/lang/Iterable;->iterator()Ljava/util/Iterator;
    move-result-object v0
    :real_subscription_lookup_loop
    invoke-interface {v0}, Ljava/util/Iterator;->hasNext()Z
    move-result v1
    if-eqz v1, :real_subscription_not_found
    invoke-interface {v0}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v1
    move-object v2, v1
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v2
    invoke-static {v2, p0}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :real_subscription_lookup_loop
    check-cast v1, Lcom/vlessforu/vpn/data/Subscription;
    return-object v1
    :real_subscription_not_found
    const/4 v0, 0x0
    return-object v0
.end method
"""
s = replace_method(s, ".method public static get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;", get_method)

active_method = r""".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;
    .locals 4
    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    const-string v2, "__all_servers__"
    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :real_active_id_ready
    const-string v1, "builtin"
    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    const/4 v2, 0x0
    invoke-virtual {v0, v2, v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    :real_active_id_ready
    sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_activeId:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/String;
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionStore;->get(Ljava/lang/String;)Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-nez v0, :real_active_result
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    :real_active_result
    return-object v0
.end method
"""
s = replace_method(s, ".method public static getActive()Lcom/vlessforu/vpn/data/Subscription;", active_method)

sig = ".method public static setActive(Ljava/lang/String;)V"
a0, b0, body = method_region(s, sig)
normal = ":normal_subscription_selected"
ni = body.find(normal)
if ni < 0:
    raise SystemExit("SubscriptionStore.setActive normal path marker missing")
tail = body[ni + len(normal):]
tail = re.sub(
    r"\s*const/4 v1, 0x0\s*\n\s*invoke-static \{v1\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled\(Z\)V",
    "",
    tail,
    count=1,
)
replacement = sig + "\n    .locals 6\n" + tail + ".end method"
s = s[:a0] + replacement + s[b0 + len(".end method"):]
# Replace the old conditional scan-mode refresh in SubscriptionStore.publish.
p, s = read("com/vlessforu/vpn/data/SubscriptionStore.smali")
sig = ".method public static publish()V"
a0, b0, publish_body = method_region(s, sig)
publish_body = re.sub(
    r"invoke-static \{\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled\(\)Z\s*\n\s*move-result v3\s*\n\s*if-eqz v3, :publish_pool_done\s*\n\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool\(\)V\s*\n\s*:publish_pool_done",
    "invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V",
    publish_body,
)
if "ScanAllSubscriptions;" in publish_body:
    raise SystemExit("Legacy scan flag remains in SubscriptionStore.publish")
if "rebuildScanPool()V" not in publish_body:
    publish_body = publish_body.replace(
        "    return-void",
        "    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V\n    return-void",
        1,
    )
s = s[:a0] + publish_body + s[b0:]
write(p, s)

# Apply the aggregate's source-aware IDs back to each original subscription.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
sig = ".method public static updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V"
a0, b0, update_body = method_region(s, sig)
if "WarpProfile;->mapPingsForSubscription" not in update_body:
    load_at = update_body.find("->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;")
    if load_at < 0:
        raise SystemExit("updatePingsForSubscription cache-loader call missing")
    result_at = update_body.find("move-result-object v0", load_at)
    if result_at < 0:
        raise SystemExit("updatePingsForSubscription cache-loader result missing")
    result_end = update_body.find("\\n", result_at)
    if result_end < 0:
        result_end = len(update_body)
    map_code = """
    # Results are keyed by __pool__:<source-id>:<profile-id>. Translate them
    # to original profile IDs before applying pings and saving the source.
    move-object/from16 v5, p0
    move-object v6, v0
    move-object/from16 v7, p1
    invoke-static {v5, v6, v7}, Lcom/vlessforu/vpn/data/WarpProfile;->mapPingsForSubscription(Ljava/util/Map;Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/Map;
    move-result-object v5
    move-object/from16 p0, v5"""
    update_body = update_body[:result_end] + map_code + update_body[result_end:]
    s = s[:a0] + update_body + s[b0:]
    write(p, s)

# Read _servers directly after rebuilding it. MainViewModel.servers is an
# asynchronous stateIn projection (usableServers); reading it immediately can
# return a stale pool, which is why adding the builtin source could show only
# the prior builtin snapshot.
p, s = read("com/vlessforu/vpn/ui/MainViewModel.smali")
sig = ".method public final testPingAll()V"
a0, b0, test_body = method_region(s, sig)
if "ServerRepository;->getCurrent()Ljava/util/List;" not in test_body:
    start = test_body.find("    iget-object v0, p0, Lcom/vlessforu/vpn/ui/MainViewModel;->servers:Lkotlinx/coroutines/flow/ReadonlyStateFlow;")
    if start < 0:
        raise SystemExit("testPingAll derived servers flow read missing")
    cast = "    check-cast v0, Ljava/util/List;"
    end = test_body.find(cast, start)
    if end < 0:
        raise SystemExit("testPingAll derived servers list cast missing")
    end += len(cast)
    direct = """    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent()Ljava/util/List;
    move-result-object v0"""
    test_body = test_body[:start] + direct + test_body[end:]
    s = s[:a0] + test_body + s[b0:]
write(p, s)

# 7. Remove the phantom-selection path from the source-row click callback.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
start = s.find('    const-string v7, "__all_servers__"')
if start >= 0:
    end_label = s.find("    :phantom_real_subscription", start)
    if end_label < 0:
        raise SystemExit("Phantom click callback end label missing")
    end = s.find("\n", end_label)
    s = s[:start] + s[end+1:]
s = s.replace(
    "    const/4 v7, 0x0\n    invoke-static {v7}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V\n",
    "",
)
write(p, s)

# 8. The scan always uses the enabled-source pool. Remove the obsolete phantom
# country-filter namespace and keep country exclusions keyed to the real source ID.
p, s = read("com/vlessforu/vpn/ui/MainViewModel.smali")
s = s.replace(
    "    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z\n    move-result v6",
    "    const/4 v6, 0x1",
)
s = s.replace('" all_sources="', '" enabled_sources="')
write(p, s)

p, s = read("com/vlessforu/vpn/ui/MainActivityKt$MainScreen$3$1$3$43$1.smali")
s = re.sub(
    r"\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled\(\)Z\s*\n\s*move-result v0\s*\n\s*if-eqz v0, :phantom_country_filter_key_ready\s*\n\s*const-string p1, \"__all_servers__\"\s*\n\s*:phantom_country_filter_key_ready\s*",
    "\n",
    s,
)
write(p, s)

# 9. Persist scan results per real source, never to the active subscription's cache
# as one merged list.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
s = s.replace(
    """    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v1
    if-eqz v1, :scan_all_flush_done
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :scan_all_flush_done""",
    """    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :scan_all_flush_done""",
)
s = re.sub(
    r"\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled\(\)Z\s*\n\s*move-result v0\s*\n\s*if-nez v0, :scan_all_skip_final_persist\s*\n\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive\(\)Lcom/vlessforu/vpn/data/Subscription;\s*\n\s*move-result-object v0\s*\n\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent\(\)Ljava/util/List;\s*\n\s*move-result-object v4\s*\n\s*invoke-static \{v0, v4\}, Lcom/vlessforu/vpn/data/ServerRepository;->persist\(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;\)V\s*\n\s*:scan_all_skip_final_persist",
    "\n    :scan_all_skip_final_persist",
    s,
    count=1,
)
s = re.sub(
    r"\s*invoke-static \{\}, Lcom/vlessforu/vpn/ui/SubscriptionScenarioState;->getSelected\(\)I\s*\n\s*move-result v10\s*\n\s*invoke-static \{v4, v10\}, Lcom/vlessforu/vpn/data/SubscriptionScenarioStore;->save\(Lcom/vlessforu/vpn/data/Subscription;I\)V",
    "",
    s,
)
write(p, s)

# Replace any legacy synthetic-subscription factory fallback left in helper paths
# with the real builtin subscription; there is no virtual source in this architecture.
for candidate in [p for d in smali_dirs for p in d.rglob("*.smali")]:
    data = candidate.read_text(encoding="utf-8", errors="replace")
    data = data.replace(
        "invoke-static {}, Lcom/vlessforu/vpn/data/PhantomSubscription;->create()Lcom/vlessforu/vpn/data/Subscription;",
        "invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;",
    )
    candidate.write_text(data, encoding="utf-8")

# Finalize all old scan-mode gates left behind in upstream helper methods.
# The historical flag represented "use all" and is now permanently true for
# multi-source fan-out, except the country-filter active-ID fast path which
# must be false so real per-source country exclusions still update normally.
for candidate in [p for d in smali_dirs for p in d.rglob("*.smali")]:
    data = candidate.read_text(encoding="utf-8", errors="replace")
    default_flag = "0x0" if candidate.name == "MainActivityKt$MainScreen$3$1$3$43$1.smali" else "0x1"
    data, replaced = re.subn(
        r"(?m)^\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled\(\)Z\s*\n(?:\s*\.line\s+\d+\s*\n)*\s*move-result ([vp]\d+)\s*$",
        lambda m: "    const/4 " + m.group(1) + ", " + default_flag,
        data,
    )
    data = re.sub(
        r"(?m)^\s*invoke-static \{[vp]\d+\}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled\(Z\)V\s*\n?",
        "",
        data,
    )
    # The current server flow is a merged pool, not a local-only list.
    data = re.sub(
        r"(?m)^\s*invoke-static \{\}, Lcom/vlessforu/vpn/data/LocalSourceSnapshot;->persistIfActive\(\)V\s*\n?",
        "",
        data,
    )
    if replaced or data != candidate.read_text(encoding="utf-8", errors="replace"):
        candidate.write_text(data, encoding="utf-8")

# Delete obsolete phantom/scenario implementation classes.
for rel in (
    "com/vlessforu/vpn/data/PhantomSubscription.smali",
    "com/vlessforu/vpn/data/LocalSourceSnapshot.smali",
    "com/vlessforu/vpn/data/ScanAllSubscriptions.smali",
    "com/vlessforu/vpn/data/SubscriptionScenarioStore.smali",
    "com/vlessforu/vpn/ui/ScanAllSubscriptionsToggle.smali",
    "com/vlessforu/vpn/ui/SubscriptionScenarioState.smali",
    "com/vlessforu/vpn/ui/SubscriptionScenarioCycleAction.smali",
    "com/vlessforu/vpn/ui/SubscriptionScenarioUi.smali",
):
    for d in smali_dirs:
        candidate = d / rel
        if candidate.exists():
            candidate.unlink()

# Verify that the runtime no longer references phantom selection, old scenario
# filtering, or the all-subscription mode flag.
all_smali = [p for d in smali_dirs for p in d.rglob("*.smali")]
joined = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in all_smali)
for forbidden in (
    "PhantomSubscription;",
    "LocalSourceSnapshot;",
    "ScanAllSubscriptions;",
    "SubscriptionScenarioStore;",
    'const-string v7, "__all_servers__"',
):
    if forbidden in joined:
        offenders = []
        for candidate in all_smali:
            for line_number, line in enumerate(candidate.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if forbidden in line:
                    offenders.append(f"{candidate.relative_to(root)}:{line_number}: {line.strip()}")
        print("LEGACY_REFERENCE_DIAGNOSTIC " + forbidden)
        for offender in offenders:
            print("LEGACY_REFERENCE " + offender)
        raise SystemExit("Legacy phantom/scenario reference remains: " + forbidden)

repo_text = find_smali("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
_, _, aggregate = method_region(repo_text, ".method public static getAllSubscriptionServers()Ljava/util/List;")
assert "SubscriptionScanStore;->isEnabled" in aggregate
assert "SubscriptionScenarioStore;" not in aggregate
assert "getAllSourceSubscriptions()Ljava/util/List;" in aggregate
assert "WarpProfile;->poolId" in aggregate
assert "TOTAL_ENABLED=" in aggregate
_, _, load_body = method_region(repo_text, ".method public static loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;")
assert "getAllSubscriptionServers()Ljava/util/List;" not in load_body
assert "virtual_subscription_load_normal" not in load_body
_, _, update_body = method_region(repo_text, ".method public static updatePingsForSubscription(Ljava/util/Map;Lcom/vlessforu/vpn/data/Subscription;)V")
assert "WarpProfile;->mapPingsForSubscription" in update_body
_, _, rebuild = method_region(repo_text, ".method public static rebuildScanPool()V")
assert "getAllSubscriptionServers()Ljava/util/List;" in rebuild
assert "getActive()" not in rebuild

main_text = find_smali("com/vlessforu/vpn/ui/MainViewModel.smali").read_text(encoding="utf-8")
_, _, scan_body = method_region(main_text, ".method public final testPingAll()V")
assert "ServerRepository;->getCurrent()Ljava/util/List;" in scan_body
assert "MainViewModel;->servers:Lkotlinx/coroutines/flow/ReadonlyStateFlow;" not in scan_body
assert "withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;" in scan_body

store_text = store_path.read_text(encoding="utf-8")
for token in ("scan_source_enabled_", "decodeBool", "encode", "toggleAll()Z", "areAllEnabled()Z"):
    assert token in store_text

sheet_candidates = [p for d in smali_dirs for p in d.rglob("*.smali") if "ServerCardKt;->SubscriptionRow(" in p.read_text(encoding="utf-8", errors="replace") and "ModeBarKt;->NavigationRow(" in p.read_text(encoding="utf-8", errors="replace")]
assert sheet_candidates
sheet_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sheet_candidates)
assert "SubscriptionScanMasterUi;->show" in sheet_text
assert "SubscriptionScanToggleUi;->show(" not in joined
card_text = find_smali("com/vlessforu/vpn/ui/components/ServerCardKt.smali").read_text(encoding="utf-8")
_, _, subscription_row = method_region(card_text, ".method public static final SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V")
assert "SubscriptionScanToggleUi;->showCompact" in subscription_row
toggle_ui_text = find_smali("com/vlessforu/vpn/ui/SubscriptionScanToggleUi.smali").read_text(encoding="utf-8")
assert "SwitchKt;->Switch(" in toggle_ui_text
master_ui_text = find_smali("com/vlessforu/vpn/ui/SubscriptionScanMasterUi.smali").read_text(encoding="utf-8")
assert "SwitchRow" in master_ui_text
assert "SubscriptionScanMasterUi;->refresh()V" in master_ui_text
assert "SubscriptionScanMasterUi;->refresh()V" in find_smali("com/vlessforu/vpn/ui/SubscriptionScanToggleAction.smali").read_text(encoding="utf-8")
assert "SubscriptionScenarioUi;" not in sheet_text

print("Per-subscription scan toggles installed. All enabled real sources are merged for every scan; active subscription remains normal; phantom and ЧС/БС add-form assignment removed.")
