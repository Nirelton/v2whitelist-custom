#!/usr/bin/env python3
"""Restore the stock animated selector and turn it into a blank four-position cycle."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.is_file():
        raise SystemExit("FAIL: required Smali file missing: " + rel)
    return p, p.read_text(encoding="utf-8")

def write(path, data):
    path.write_text(data, encoding="utf-8")

def method_region(source, signature):
    start = source.find(signature)
    end = source.find(".end method", start)
    if start < 0 or end < 0:
        raise SystemExit("FAIL: method missing: " + signature)
    return start, end + len(".end method"), source[start:end + len(".end method")]

# A Compose snapshot state is used so changing the index invalidates the
# original composable scope. No filter/WARP/business logic is connected yet.
mode_state = r""".class public final Lcom/vlessforu/vpn/data/ModeState;
.super Ljava/lang/Object;

.field private static final state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;

.method static constructor <clinit>()V
    .locals 1
    const/4 v0, 0x0
    invoke-static {v0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v0
    invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v0
    sput-object v0, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    return-void
.end method

.method public static getMode()I
    .locals 1
    sget-object v0, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Integer;
    invoke-virtual {v0}, Ljava/lang/Integer;->intValue()I
    move-result v0
    return v0
.end method

.method public static setMode(I)V
    .locals 2
    if-ltz p0, :mode_zero
    const/4 v0, 0x3
    if-le p0, v0, :mode_store
    const/4 p0, 0x3
    goto :mode_store
    :mode_zero
    const/4 p0, 0x0
    :mode_store
    invoke-static {p0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v0
    sget-object v1, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v1, v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
    return-void
.end method

.method public static nextMode()V
    .locals 1
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v0
    add-int/lit8 v0, v0, 0x1
    and-int/lit8 v0, v0, 0x3
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V
    return-void
.end method
"""
write(smali / "com/vlessforu/vpn/data/ModeState.smali", mode_state)

callback = r""".class public final Lcom/vlessforu/vpn/ui/ModeSelectCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 1
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->nextMode()V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
write(smali / "com/vlessforu/vpn/ui/ModeSelectCallback.smali", callback)

# Keep the stock 248dp x 34dp animated selector. Replace its Boolean target
# with the snapshot-backed index 0..3, and replace the old callback with a
# visual-only cycle callback.
server_path, server = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
selector_sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = method_region(server, selector_sig)

old_callback = "    move-object/from16 v1, p1"
new_callback = """    new-instance v1, Lcom/vlessforu/vpn/ui/ModeSelectCallback;
    invoke-direct {v1}, Lcom/vlessforu/vpn/ui/ModeSelectCallback;-><init>()V"""
if body.count(old_callback) != 1:
    raise SystemExit("FAIL: original selector callback binding changed")
body = body.replace(old_callback, new_callback, 1)

old_target = """    const/high16 v8, 0x3f800000    # 1.0f

    .line 61
    .line 62
    if-eqz v0, :cond_3

    .line 63
    .line 64
    move v2, v8

    .line 65
    goto :goto_3

    .line 66
    :cond_3
    const/4 v2, 0x0

    .line 67
    :goto_3"""
new_target = """    const/high16 v8, 0x3f800000    # 1.0f
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v2
    int-to-float v2, v2
    :goto_3"""
if old_target not in body:
    raise SystemExit("FAIL: original Boolean animation target block changed")
body = body.replace(old_target, new_target, 1)
server = server[:a] + body + server[b:]
write(server_path, server)

# The stock moving pill used half the track width for a binary switch.
# Quarter the pill and its offset multiplier for four equal positions.
content_path, content = read("androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali")
invoke_sig = ".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
ma, mb, invoke_body = method_region(content, invoke_sig)
ps = invoke_body.find(":pswitch_1")
pe = invoke_body.find(":pswitch_2", ps)
if ps < 0 or pe < 0:
    raise SystemExit("FAIL: stock selector content lambda branch not found")
branch = invoke_body[ps:pe]
old_width = "    const/high16 v7, 0x40000000    # 2.0f\n\n    .line 721\n    .line 722\n    div-float/2addr v0, v7"
new_width = "    const/high16 v7, 0x40800000    # 4.0f\n\n    .line 721\n    .line 722\n    div-float/2addr v0, v7"
if old_width not in branch:
    raise SystemExit("FAIL: original half-width indicator calculation changed")
branch = branch.replace(old_width, new_width, 1)

# The original two labels and icons are intentionally blank at this stage.
branch, icon_count = re.subn(
    r"(?m)^\s*invoke-static/range \{v15 \.\. v22\}, "
    r"Landroidx/compose/material3/IconKt;->Icon-ww6aTOc\([^\n]*\)V\s*\n",
    "",
    branch
)
branch, text_count = re.subn(
    r"(?m)^\s*invoke-static/range \{v41 \.\. v62\}, "
    r"Landroidx/compose/material3/TextKt;->Text-Nvy7gAk\([^\n]*\)V\s*\n",
    "",
    branch
)
if icon_count != 2 or text_count != 2:
    raise SystemExit(f"FAIL: expected 2 icons and 2 labels to blank; found icons={icon_count}, labels={text_count}")
invoke_body = invoke_body[:ps] + branch + invoke_body[pe:]
content = content[:ma] + invoke_body + content[mb:]
write(content_path, content)

# Remove standalone Auto/WARP rows. The four empty positions occupy the
# original selector slot; subscription controls and the adjacent + remain.
modebar_path, modebar = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
modebar_sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a, b, modebar_body = method_region(modebar, modebar_sig)
modebar_body, warp_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    modebar_body
)
modebar_body, auto_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/AutoModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    modebar_body
)
if "WarpModeToggle;->Show" in modebar_body or "AutoModeToggle;->Show" in modebar_body:
    raise SystemExit("FAIL: separate Auto/WARP row remains in ModeBar")
modebar = modebar[:a] + modebar_body + modebar[b:]
write(modebar_path, modebar)

layout_path, layout = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
if layout.count("ServerCardKt;->ModeToggleSwitch") != 2:
    raise SystemExit("FAIL: original selector call sites changed")
if "WarpModeToggle;->Show" in layout or "AutoModeToggle;->Show" in layout:
    raise SystemExit("FAIL: separate Auto/WARP row remains in responsive layout")

# Fail closed on the exact visual-only four-position implementation.
assert "ModeState;->getMode()I" in server_path.read_text(encoding="utf-8")
assert "ModeState;->nextMode()V" in (smali / "com/vlessforu/vpn/ui/ModeSelectCallback.smali").read_text(encoding="utf-8")
assert "0x40800000    # 4.0f" in content_path.read_text(encoding="utf-8")
assert "ModeSwitchHelperKt" not in server_path.read_text(encoding="utf-8")
print(f"PASS: restored stock selector as four blank positions; 1/4-width animated indicator; labels/icons removed ({text_count}/{icon_count}); standalone WARP/Auto rows removed (WARP={warp_count}, Auto={auto_count}).")
