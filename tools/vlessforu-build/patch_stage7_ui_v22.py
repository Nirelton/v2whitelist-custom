#!/usr/bin/env python3
"""Stage 7 UI correction for VlessForU 2.2.0: inline scan switch + visible add-form filter."""
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
def find(rel):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)>1: raise SystemExit(f"Duplicate {rel}: {hits}")
    if hits: return hits[0]
    p=dirs[0]/rel; p.parent.mkdir(parents=True,exist_ok=True); return p

# A compact switch replaces the subscription radio selector. Tapping the row itself
# still selects the active source; local tunnels retain their original radio button.
write=find("com/vlessforu/vpn/ui/SubscriptionScanRowUi.smali")
write.write_text(r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanRowUi;
.super Ljava/lang/Object;
.method public static show(Lcom/vlessforu/vpn/data/Subscription;ZLkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;)V
    .locals 8
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v0
    if-eqz v0, :scan_switch
    const/4 v0, 0x0
    const/4 v1, 0x0
    const/4 v2, 0x0
    const/16 v3, 0x30
    invoke-static {p1, p2, v0, v1, v2, p3, v3}, Landroidx/compose/material3/CardKt;->RadioButton(ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/material3/RadioButtonColors;Landroidx/compose/runtime/GapComposer;I)V
    return-void
    :scan_switch
    const v0, 0x6f1b3a23
    invoke-virtual {p3, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V
    invoke-virtual {p3}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;
    move-result-object v1
    sget-object v2, Landroidx/compose/runtime/Composer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;
    if-ne v1, v2, :state_ready
    invoke-static {p0}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v2
    invoke-static {v2}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v2
    invoke-static {v2}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v1
    invoke-virtual {p3, v1}, Landroidx/compose/runtime/GapComposer;->updateRememberedValue(Ljava/lang/Object;)V
    :state_ready
    check-cast v1, Landroidx/compose/runtime/MutableState;
    invoke-interface {v1}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Ljava/lang/Boolean;
    invoke-virtual {v2}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v2
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    new-instance v4, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;
    invoke-direct {v4, v3, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;-><init>(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V
    const/4 v3, 0x0
    const/16 v5, 0x30
    invoke-static {v2, v4, v3, p3, v5}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V
    const/4 v0, 0x0
    invoke-virtual {p3, v0}, Landroidx/compose/runtime/GapComposer;->end(Z)V
    return-void
.end method
""",encoding="utf-8")

# Replace only the RadioButton inside SubscriptionRow with the compact per-source switch.
p=find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
s=p.read_text(encoding="utf-8")
sig=".method public static final SubscriptionRow("
a=s.find(sig); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("SubscriptionRow method missing")
body=s[a:b]
old="    invoke-static/range {v2 .. v8}, Landroidx/compose/material3/CardKt;->RadioButton(ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/material3/RadioButtonColors;Landroidx/compose/runtime/GapComposer;I)V"
new="    invoke-static {p0, p1, p3, p7}, Lcom/vlessforu/vpn/ui/SubscriptionScanRowUi;->show(Lcom/vlessforu/vpn/data/Subscription;ZLkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;)V"
if body.count(old)!=1:
    raise SystemExit(f"Expected one SubscriptionRow radio call, found {body.count(old)}")
body=body.replace(old,new,1)
p.write_text(s[:a]+body+s[b:],encoding="utf-8")

# Remove the previous extra switch row below the subscription.
p=find("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
s=p.read_text(encoding="utf-8")
extra="    invoke-static {v2, v6}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V"
if s.count(extra)!=1:
    raise SystemExit(f"Expected one obsolete below-row switch, found {s.count(extra)}")
s=s.replace(extra,"",1)

# The destination selector belongs inside the add form, between its fields and action
# button. Do not gate it on the add button's enabled state.
if "subscription_filter_picker_skip" in s:
    s=s.replace("    if-eqz v4, :subscription_filter_picker_skip\n","",1)
    s=s.replace("    :subscription_filter_picker_skip\n","",1)
else:
    raise SystemExit("Previous destination picker block not found")
if "SubscriptionFilterUi;->show" not in s:
    raise SystemExit("Destination selector call disappeared")
p.write_text(s,encoding="utf-8")

# Fail-closed guards for the exact UI placement and no duplicate below-row control.
mode=p.parent/"ModeBarKt.smali"
ms=mode.read_text(encoding="utf-8")
assert "SubscriptionScanRowUi;->show" in ms
assert "CardKt;->RadioButton" not in ms[ms.find(sig):ms.find(".end method",ms.find(sig))]
assert "SubscriptionScanToggleUi;->show" not in s
assert "SubscriptionFilterUi;->show" in s
assert "if-eqz v4, :subscription_filter_picker_skip" not in s
print("STAGE7_UI_OK: scan switch replaces subscription radio; add-form ЧС/БС selector always visible")
