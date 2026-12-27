from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
smali = next(root.glob("smali*"))
server = smali / "com/vlessforu/vpn/ui/components/ServerCardKt.smali"
lam = smali / "androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali"
offset = smali / "com/vlessforu/vpn/ui/components/ModeToggleSwitchKt$$ExternalSyntheticLambda0.smali"
s, l, o = server.read_text(), lam.read_text(), offset.read_text()

needle = "    move-object/from16 v12, p3\n"
assert s.count(needle) == 1
s = s.replace(needle, needle + "\n    invoke-static {v0}, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->initialize(Z)V\n", 1)

needle = "    const/high16 v7, 0x40000000    # 2.0f\n\n    .line 722"
assert l.count(needle) == 1
l = l.replace(needle, "    const/high16 v7, 0x40400000    # 3.0f\n\n    .line 722", 1)

# Preserve the callback before compiler temporaries reuse parameter registers.
assert l.count("    .locals 63\n") == 1
l = l.replace("    .locals 63\n", "    .locals 64\n", 1)
cast = "    check-cast v13, Lkotlin/jvm/functions/Function1;\n"
assert l.count(cast) == 1
l = l.replace(cast, cast + "    move-object/from16 v63, v13\n", 1)

# Keep both original Boolean callbacks, while tracking the corresponding segment.
assert l.count("new-instance v15, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;") == 1
l = l.replace("new-instance v15, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;", "new-instance v15, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;", 1)
old = "invoke-direct {v15, v2, v13, v7}, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;-><init>(ZLkotlin/jvm/functions/Function1;I)V"
assert l.count(old) == 1
l = l.replace(old, old.replace("Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;", "Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;"), 1)
pos = l.find("new-instance v15, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;")
pos2 = l.find("invoke-direct {v15, v2, v13, v7}", pos)
idx = l.rfind("const/4 v7, 0x2", pos, pos2)
assert idx >= 0
l = l[:idx] + l[idx:].replace("const/4 v7, 0x2", "const/4 v7, 0x0", 1)

assert l.count("new-instance v13, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;") == 1
l = l.replace("new-instance v13, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;", "new-instance v13, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;", 1)
old = "invoke-direct {v13, v1, v8, v10}, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;-><init>(ZLkotlin/jvm/functions/Function1;I)V"
assert l.count(old) == 1
l = l.replace(old, old.replace("Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;", "Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;"), 1)
pos = l.find("new-instance v13, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;")
pos2 = l.find("invoke-direct {v13, v1, v8, v10}", pos)
idx = l.rfind("const/4 v10, 0x3", pos, pos2)
assert idx >= 0
l = l[:idx] + l[idx:].replace("const/4 v10, 0x3", "const/4 v10, 0x1", 1)

# Save the original Boolean callback in v63, then append the third weighted segment
# inside the existing Row, immediately before its final end().
start = l.find(":pswitch_1")
stop = l.find(":pswitch_2", start)
assert start >= 0 and stop > start
chunk = l[start:stop]
ends = list(re.finditer(r"    invoke-virtual \{v7, v15\}, Landroidx/compose/runtime/GapComposer;->end\(Z\)V", chunk))
assert len(ends) == 3, len(ends)
insert = start + ends[-1].start()
third = """    # Third equal-width, intentionally unlabeled segment.
    sget-object v0, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    new-instance v1, Landroidx/compose/foundation/layout/LayoutWeightElement;
    const/high16 v2, 0x3f800000
    const/4 v3, 0x1
    invoke-direct {v1, v2, v3}, Landroidx/compose/foundation/layout/LayoutWeightElement;-><init>(FZ)V
    invoke-interface {v1, v0}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v0
    sget-object v1, Landroidx/compose/foundation/layout/SizeKt;->FillWholeMaxHeight:Landroidx/compose/foundation/layout/FillElement;
    invoke-interface {v0, v1}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v0
    new-instance v1, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;
    move/from16 v2, v24
    move-object/from16 v3, v63
    const/4 v4, 0x2
    invoke-direct {v1, v2, v3, v4}, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;-><init>(ZLkotlin/jvm/functions/Function1;I)V
    move-object v4, v1
    const/4 v1, 0x0
    const/4 v2, 0x0
    const/4 v3, 0x0
    const/16 v5, 0xf
    invoke-static/range {v0 .. v5}, Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default(Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Lkotlin/jvm/functions/Function0;I)Landroidx/compose/ui/Modifier;
    move-result-object v0
    invoke-static {v7, v0}, Landroidx/compose/foundation/layout/OffsetKt;->Spacer(Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V

"""
l = l[:insert] + third + l[insert:]

# Offset reads the snapshot-backed tri-state position, scaled by one-third width.
pattern = r"    check-cast p0, Landroidx/compose/runtime/State;\n.*?    move-result p0"
replacement = """    check-cast p1, Landroidx/compose/ui/unit/Density;

    invoke-virtual {p1}, Ljava/lang/Object;->getClass()Ljava/lang/Class;

    invoke-static {}, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->getPosition()I
    move-result p0
    int-to-float p0, p0"""
o, n = re.subn(pattern, replacement, o, count=1, flags=re.S)
assert n == 1

state = """.class public final Lcom/vlessforu/vpn/ui/components/SelectorModeState;
.super Ljava/lang/Object;
.field private static final position:Landroidx/compose/runtime/ParcelableSnapshotMutableState;

.method static constructor <clinit>()V
    .locals 1
    const/4 v0, -0x1
    invoke-static {v0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v0
    invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v0
    sput-object v0, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->position:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    return-void
.end method

.method public static initialize(Z)V
    .locals 1
    sget-object v0, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->position:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Number;
    invoke-virtual {v0}, Ljava/lang/Number;->intValue()I
    move-result v0
    const/4 v1, -0x1
    if-ne v0, v1, :done
    if-eqz p0, :blacklist
    const/4 v0, 0x1
    goto :set
:blacklist
    const/4 v0, 0x0
:set
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->setPosition(I)V
:done
    return-void
.end method

.method public static setPosition(I)V
    .locals 1
    sget-object v0, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->position:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-static {p0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object p0
    invoke-virtual {v0, p0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
    return-void
.end method

.method public static getPosition()I
    .locals 1
    sget-object v0, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->position:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Number;
    invoke-virtual {v0}, Ljava/lang/Number;->intValue()I
    move-result v0
    return v0
.end method
"""
callback = """.class public final Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final active:Z
.field private final callback:Lkotlin/jvm/functions/Function1;
.field private final position:I

.method public constructor <init>(ZLkotlin/jvm/functions/Function1;I)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-boolean p1, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->active:Z
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->callback:Lkotlin/jvm/functions/Function1;
    iput p3, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->position:I
    return-void
.end method

.method public final invoke()Ljava/lang/Object;
    .locals 3
    iget v0, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->position:I
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/components/SelectorModeState;->setPosition(I)V
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->callback:Lkotlin/jvm/functions/Function1;
    iget-boolean v1, p0, Lcom/vlessforu/vpn/ui/components/SelectorModeCallback;->active:Z
    invoke-static {v1}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-interface {v0, v1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
for p, data in [
    (smali / "com/vlessforu/vpn/ui/components/SelectorModeState.smali", state),
    (smali / "com/vlessforu/vpn/ui/components/SelectorModeCallback.smali", callback),
]:
    if p.exists():
        raise SystemExit(f"refusing to overwrite {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data)

server.write_text(s)
lam.write_text(l)
offset.write_text(o)

assert l.count("SelectorModeCallback;-><init>(ZLkotlin/jvm/functions/Function1;I)V") == 3
assert "const/high16 v7, 0x40400000    # 3.0f" in l
assert "SelectorModeState;->getPosition()I" in o
assert "SelectorModeState;->initialize(Z)V" in s
print("Tri-state selector patched: equal thirds, blank third segment, observable selection state 0/1/2.")
