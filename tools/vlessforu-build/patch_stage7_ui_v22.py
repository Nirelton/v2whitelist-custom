#!/usr/bin/env python3
"""Stage 9 UI correction: no active-source radio; always-visible add destination selector."""
from pathlib import Path
import re
import sys

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
def find(rel):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)>1: raise SystemExit(f"Duplicate {rel}: {hits}")
    if hits: return hits[0]
    p=dirs[0]/rel; p.parent.mkdir(parents=True,exist_ok=True); return p

# Compact per-source scan switch helper. No active-source RadioButton is rendered;
# the switch is placed at the trailing edge of the same subscription row.
write=find("com/vlessforu/vpn/ui/SubscriptionScanRowUi.smali")
write.write_text(r""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanRowUi;
.super Ljava/lang/Object;
.method public static show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V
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
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v6
    new-instance v3, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;
    invoke-direct {v3, v6, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleCallback;-><init>(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V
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
""",encoding="utf-8")

# Render only the per-source scan switch in the subscription row, after its content.
p=find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
s=p.read_text(encoding="utf-8")
sig=".method public static final SubscriptionRow("
a=s.find(sig); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("SubscriptionRow method missing")
body=s[a:b]
radio_call="    invoke-static/range {v2 .. v8}, Landroidx/compose/material3/CardKt;->RadioButton(ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/material3/RadioButtonColors;Landroidx/compose/runtime/GapComposer;I)V"
if body.count(radio_call) != 1:
    raise SystemExit(f"Expected exactly one active-source RadioButton call, found {body.count(radio_call)}")
body=body.replace(radio_call, "", 1)
save="    move-object/from16 v1, p0"
if body.count(save)<1: raise SystemExit("SubscriptionRow source capture missing")
if "    .locals 39" not in body: raise SystemExit("SubscriptionRow locals count changed")
body=body.replace("    .locals 39","    .locals 40",1)
if "move-object/from16 v39, p0" not in body:
    body=body.replace(save,save+"\n    move-object/from16 v39, p0",1)
row_end="    invoke-virtual {v7, v12}, Landroidx/compose/runtime/GapComposer;->end(Z)V"
if body.count(row_end)<1: raise SystemExit("SubscriptionRow outer end missing")
row_end_at=body.rfind(row_end)
inline="""    move-object/from16 v2, v39
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v2
    if-nez v2, :vfu_local_tunnel_no_scan_switch
    move-object/from16 v2, v39
    invoke-static {v2, v7}, Lcom/vlessforu/vpn/ui/SubscriptionScanRowUi;->show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V
    :vfu_local_tunnel_no_scan_switch
"""+row_end
if "SubscriptionScanRowUi;->show" not in body:
    body=body[:row_end_at]+inline+body[row_end_at+len(row_end):]
p.write_text(s[:a]+body+s[b:],encoding="utf-8")

# Remove the previous extra switch row below the subscription.
p=find("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
s=p.read_text(encoding="utf-8")
extra="    invoke-static {v2, v6}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V"
if s.count(extra)!=1:
    raise SystemExit(f"Expected one obsolete below-row switch, found {s.count(extra)}")
s=s.replace(extra,"",1)

# Destination selection is independent of WARP generation and add-button enablement.
# Always render it in the add-subscription form before the action button.
gate = "    if-eqz v4, :subscription_filter_picker_skip\n"
if s.count(gate) != 1:
    raise SystemExit("Expected one destination picker visibility gate")
s = s.replace(gate, "", 1)
label = "    :subscription_filter_picker_skip\n"
if s.count(label) != 1:
    raise SystemExit("Expected one destination picker skip label")
s = s.replace(label, "", 1)
if "SubscriptionFilterUi;->show" not in s:
    raise SystemExit("Destination selector call disappeared")
p.write_text(s,encoding="utf-8")

# Fail-closed guards for the exact 2.1.1/3.1.c inline row layout.
mode=p.parent/"ModeBarKt.smali"
ms=mode.read_text(encoding="utf-8")
row=ms[ms.find(sig):ms.find(".end method",ms.find(sig))]
assert "SubscriptionScanRowUi;->show" in row
assert "CardKt;->RadioButton" not in row
assert "RadioButton" not in row
assert row.index("SubscriptionScanRowUi;->show") > row.index("invoke-virtual {v7, v12}")
assert "    .locals 40" in row
assert "move-object/from16 v39, p0" in row
assert "move-object/from16 v2, v39" in row
assert "invoke-static {v2, v7}, Lcom/vlessforu/vpn/ui/SubscriptionScanRowUi;->show" in row
helper_text=write.read_text(encoding="utf-8")
assert "SwitchKt;->Switch(" in helper_text
assert "ModeToggleSwitch" not in helper_text
assert "SubscriptionScanToggleUi;->show" not in s
assert "SubscriptionFilterUi;->show" in s
assert "subscription_filter_picker_skip" not in s
print("STAGE9_UI_OK: no RadioButton in subscription row; scan switch inline; add-form ЧС/БС selector unconditional and independent of WARP/add-button state")
