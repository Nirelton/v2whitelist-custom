#!/usr/bin/env python3
"""Add one inert visual button inside the stock VlessForU binary mode selector."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali_roots = list(root.glob("smali*"))
if len(smali_roots) < 1:
    raise SystemExit("No smali directories found")

rel = Path("androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali")
matches = [p / rel for p in smali_roots if (p / rel).is_file()]
if len(matches) != 1:
    raise SystemExit(f"Expected one stock selector lambda, found {len(matches)}")
path = matches[0]
source = path.read_text(encoding="utf-8")

# Insert a third, narrow, weighted Spacer after the two original selector
# segments. It uses only Compose/Foundation classes already present in stock.
import re
branch_start = source.find(":pswitch_1")
branch_end = source.find(":pswitch_2", branch_start)
if branch_start < 0 or branch_end < 0:
    raise SystemExit("Stock selector composition branch was not found")
goto = source.rfind("goto :goto_1a", branch_start, branch_end)
end_calls = list(re.finditer(
    r"invoke-virtual \{v7, v15\}, Landroidx/compose/runtime/GapComposer;->end\(Z\)V",
    source[branch_start:goto],
))
if len(end_calls) != 3:
    raise SystemExit(f"Expected three closing composition nodes, found {len(end_calls)}")
insert_at = branch_start + end_calls[-1].start()

button = """    # Empty weighted button: narrow third slot inside the original selector Row.
    sget-object v60, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    const v61, 0x3df5c28f
    const/16 v62, 0x1
    new-instance v0, Landroidx/compose/foundation/layout/LayoutWeightElement;
    move/from16 v1, v61
    move/from16 v2, v62
    invoke-direct {v0, v1, v2}, Landroidx/compose/foundation/layout/LayoutWeightElement;-><init>(FZ)V
    move-object/from16 v1, v60
    invoke-interface {v0, v1}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v60
    sget-object v0, Landroidx/compose/foundation/layout/SizeKt;->FillWholeMaxHeight:Landroidx/compose/foundation/layout/FillElement;
    move-object/from16 v1, v60
    invoke-interface {v1, v0}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v60
    const/high16 v0, 0x40800000
    invoke-static {v0}, Landroidx/compose/foundation/shape/RoundedCornerShapeKt;->RoundedCornerShape-0680j_4(F)Landroidx/compose/foundation/shape/RoundedCornerShape;
    move-result-object v0
    sget-object v61, Landroidx/compose/material3/ColorSchemeKt;->LocalColorScheme:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    move-object/from16 v1, v61
    invoke-virtual {v7, v1}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v61
    check-cast v61, Landroidx/compose/material3/ColorScheme;
    move-object/from16 v1, v61
    iget-wide v2, v1, Landroidx/compose/material3/ColorScheme;->outlineVariant:J
    move-object/from16 v1, v60
    invoke-static {v1, v2, v3, v0}, Landroidx/compose/foundation/ImageKt;->background-bw27NRU(Landroidx/compose/ui/Modifier;JLandroidx/compose/ui/graphics/Shape;)Landroidx/compose/ui/Modifier;
    move-result-object v60
    move-object/from16 v57, v60
    const/16 v58, 0x0
    const/16 v59, 0x0
    const/16 v60, 0x0
    new-instance v0, Lcom/vlessforu/vpn/ui/components/EmptyModeButtonCallback;
    invoke-direct {v0}, Lcom/vlessforu/vpn/ui/components/EmptyModeButtonCallback;-><init>()V
    move-object/from16 v61, v0
    const/16 v62, 0xf
    invoke-static/range {v57 .. v62}, Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default(Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Lkotlin/jvm/functions/Function0;I)Landroidx/compose/ui/Modifier;
    move-result-object v60
    move-object/from16 v1, v60
    invoke-static {v7, v1}, Landroidx/compose/foundation/layout/OffsetKt;->Spacer(Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V"""
source = source[:insert_at] + button + "\n\n" + source[insert_at:]

callback_rel = Path("com/vlessforu/vpn/ui/components/EmptyModeButtonCallback.smali")
callback_path = None
for base in smali_roots:
    candidate = base / callback_rel
    if candidate.exists():
        raise SystemExit("EmptyModeButtonCallback already exists; refusing to overwrite")
    if callback_path is None:
        callback_path = candidate
callback_path.parent.mkdir(parents=True, exist_ok=True)
callback_path.write_text(""".class public final Lcom/vlessforu/vpn/ui/components/EmptyModeButtonCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public final invoke()Ljava/lang/Object;
    .locals 1
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

path.write_text(source, encoding="utf-8")

# Fail closed: exact stock insertion, callback, and no helper dependency.
patched = path.read_text(encoding="utf-8")
assert patched.count("EmptyModeButtonCallback;-><init>()V") == 1
assert "FourModeSwitchContent" not in patched
assert "Lcom/vlessforu/modehelper/" not in patched
print("Patched stock VlessForU selector: one inert third button inside original switch.")
