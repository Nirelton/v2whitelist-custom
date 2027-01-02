#!/usr/bin/env python3
"""Stage 26: real compact BLACK/WHITE/AUTO selector with three working hit targets."""
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs: raise SystemExit("No smali directories")
def find(rel, create=False):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)>1: raise SystemExit(f"Duplicate {rel}: {hits}")
    if hits: return hits[0]
    if create:
        p=dirs[0]/rel; p.parent.mkdir(parents=True,exist_ok=True); return p
    raise SystemExit(f"Missing {rel}")
def region(src,sig):
    a=src.find(sig); b=src.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing method: "+sig)
    return a,b,src[a:b]
def replace_method(src,sig,new):
    a,b,_=region(src,sig)
    return src[:a]+new+src[b+len(".end method"):]

# 1. Persistent AUTO mode flag. It is separate from the existing BLACK/WHITE Boolean.
store=find("com/vlessforu/vpn/data/ModeSelectionStore.smali",True)
store.write_text(""" .class public final Lcom/vlessforu/vpn/data/ModeSelectionStore;
.super Ljava/lang/Object;
.method public static isAutoMode()Z
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "vfu_auto_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    return v0
.end method
.method public static setAutoMode(Z)V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "vfu_auto_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Z)Z
    const-string v1, "VFU_MODE"
    if-eqz p0, :auto_disabled
    const-string v2, "AUTO_MODE_ENABLED"
    goto :auto_log
    :auto_disabled
    const-string v2, "AUTO_MODE_DISABLED"
    :auto_log
    invoke-static {v1, v2}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    return-void
.end method
""".lstrip(),encoding="utf-8")

# 2. AUTO bypasses subscription assignment filtering; enabled-source checks remain intact.
filter_path=find("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
f=filter_path.read_text(encoding="utf-8")
sig=".method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z"
a,b,body=region(f,sig)
if "ModeSelectionStore;->isAutoMode()Z" not in body:
    anchor=sig+"\n    .locals 5"
    if anchor not in body: raise SystemExit("shouldInclude locals anchor changed")
    body=body.replace(anchor,anchor+"""
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeSelectionStore;->isAutoMode()Z
    move-result v4
    if-eqz v4, :auto_filter_continue
    const/4 v0, 0x1
    return v0
    :auto_filter_continue
""",1)
f=f[:a]+body+f[b:]
filter_path.write_text(f,encoding="utf-8")

# 3. Wrap only the UI callback. The original ViewModel lambda remains untouched.
normal=find("com/vlessforu/vpn/ui/components/ModeNormalCallback.smali",True)
normal.write_text(""" .class public final Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final callback:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;->callback:Lkotlin/jvm/functions/Function1;
    return-void
.end method
.method public final getOriginal()Lkotlin/jvm/functions/Function1;
    .locals 1
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;->callback:Lkotlin/jvm/functions/Function1;
    return-object v0
.end method
.method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeSelectionStore;->setAutoMode(Z)V
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;->callback:Lkotlin/jvm/functions/Function1;
    invoke-interface {v0, p1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    return-object v0
.end method
""".lstrip(),encoding="utf-8")
# 4. Animate the existing thumb to the middle for AUTO. Keep original track width (248dp).
bar_path=find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
bar=bar_path.read_text(encoding="utf-8")
sig=".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a,b,body=region(bar,sig)
anchor="    if-eqz v0, :cond_3"
if body.count(anchor)!=1: raise SystemExit("ModeToggleSwitch animation branch anchor not unique")
body=body.replace(anchor,"""    invoke-static {}, Lcom/vlessforu/vpn/data/ModeSelectionStore;->isAutoMode()Z
    move-result v2
    if-eqz v2, :mode_not_auto
    const/high16 v2, 0x3f000000    # 0.5f
    goto :goto_3
    :mode_not_auto
    if-eqz v0, :cond_3""",1)
call_anchor="    invoke-direct {v8, v2, v0, v1}, Lcom/vlessforu/vpn/servers/ServerTester$$ExternalSyntheticLambda1;-><init>(Landroidx/compose/runtime/State;ZLkotlin/jvm/functions/Function1;)V"
call_replacement="""    new-instance v9, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
    invoke-direct {v9, v1}, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;-><init>(Lkotlin/jvm/functions/Function1;)V
    invoke-direct {v8, v2, v0, v9}, Lcom/vlessforu/vpn/servers/ServerTester$$ExternalSyntheticLambda1;-><init>(Landroidx/compose/runtime/State;ZLkotlin/jvm/functions/Function1;)V"""
if body.count(call_anchor)!=1: raise SystemExit("ModeToggleSwitch callback call anchor not unique")
body=body.replace(call_anchor,call_replacement,1)
bar=bar[:a]+body+bar[b:]
bar_path.write_text(bar,encoding="utf-8")

# 5. Add a compact, equal-weight, full-height clickable AUTO text segment.
#    It is inserted inside the existing Row, before the Row's final end().
auto=dirs[0]/"com/vlessforu/vpn/ui/components/ModeAutoSegment.smali"
auto.parent.mkdir(parents=True,exist_ok=True)
auto.write_text(""" .class public final Lcom/vlessforu/vpn/ui/components/ModeAutoSegment;
.super Ljava/lang/Object;
.method public static final Content(Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V
    .locals 23
    const-string v0, "AUTO"
    sget-object v1, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    new-instance v2, Landroidx/compose/foundation/layout/LayoutWeightElement;
    const/high16 v3, 0x3f800000
    const/4 v4, 0x1
    invoke-direct {v2, v3, v4}, Landroidx/compose/foundation/layout/LayoutWeightElement;-><init>(FZ)V
    invoke-interface {v1, v2}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v1
    sget-object v2, Landroidx/compose/foundation/layout/SizeKt;->FillWholeMaxHeight:Landroidx/compose/foundation/layout/FillElement;
    invoke-interface {v1, v2}, Landroidx/compose/ui/Modifier;->then(Landroidx/compose/ui/Modifier;)Landroidx/compose/ui/Modifier;
    move-result-object v1
    new-instance v5, Lcom/vlessforu/vpn/ui/components/ModeAutoClick;
    move-object/from16 v7, p0
    check-cast v7, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
    invoke-direct {v5, v7}, Lcom/vlessforu/vpn/ui/components/ModeAutoClick;-><init>(Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;)V
    const/4 v2, 0x0
    const/4 v3, 0x0
    const/4 v4, 0x0
    const/16 v6, 0xf
    invoke-static/range {v1 .. v6}, Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default(Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Lkotlin/jvm/functions/Function0;I)Landroidx/compose/ui/Modifier;
    move-result-object v1
    const-wide/16 v2, 0x0
    const-wide/16 v4, 0x0
    const/4 v6, 0x0
    const/4 v7, 0x0
    const-wide/16 v8, 0x0
    const/4 v10, 0x0
    new-instance v11, Landroidx/compose/ui/text/style/TextAlign;
    const/4 v12, 0x3
    invoke-direct {v11, v12}, Landroidx/compose/ui/text/style/TextAlign;-><init>(I)V
    const-wide/16 v12, 0x0
    const/4 v14, 0x0
    const/4 v15, 0x1
    const/16 v16, 0x1
    const/16 v17, 0x1
    sget-object v18, Landroidx/compose/material3/TypographyKt;->LocalTypography:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    move-object/from16 v8, p1
    move-object/from16 v9, v18
    invoke-virtual {v8, v9}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v18
    check-cast v18, Landroidx/compose/material3/Typography;
    move-object/from16 v10, v18
    iget-object v10, v10, Landroidx/compose/material3/Typography;->labelMedium:Landroidx/compose/ui/text/TextStyle;
    move-object/from16 v18, v10
    move-object/from16 v19, p1
    const/16 v20, 0x30
    const/16 v21, 0x30
    const/16 v22, 0x0
    invoke-static/range {v0 .. v22}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk(Ljava/lang/String;Landroidx/compose/ui/Modifier;JJLandroidx/compose/ui/text/font/FontWeight;Landroidx/compose/ui/text/font/SystemFontFamily;JLandroidx/compose/ui/text/style/TextDecoration;Landroidx/compose/ui/text/style/TextAlign;JIZIILandroidx/compose/ui/text/TextStyle;Landroidx/compose/runtime/GapComposer;III)V
    return-void
.end method
""".lstrip(),encoding="utf-8")

click=dirs[0]/"com/vlessforu/vpn/ui/components/ModeAutoClick.smali"
click.write_text(""" .class public final Lcom/vlessforu/vpn/ui/components/ModeAutoClick;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final callback:Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
.method public constructor <init>(Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/components/ModeAutoClick;->callback:Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
    return-void
.end method
.method public final invoke()Ljava/lang/Object;
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/components/ModeAutoClick;->callback:Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;
    invoke-virtual {v0}, Lcom/vlessforu/vpn/ui/components/ModeNormalCallback;->getOriginal()Lkotlin/jvm/functions/Function1;
    move-result-object v0
    const/4 v1, 0x1
    invoke-static {v1}, Lcom/vlessforu/vpn/data/ModeSelectionStore;->setAutoMode(Z)V
    const/4 v1, 0x0
    invoke-static {v1}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-interface {v0, v1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""".lstrip(),encoding="utf-8")

dollar=chr(36)
text_path=find("androidx/compose/foundation/text/TextFieldScrollKt"+dollar+dollar+"ExternalSyntheticLambda0.smali")
t=text_path.read_text(encoding="utf-8")
text_desc=next(line.split()[-1] for line in t.splitlines() if line.startswith(".class "))
if "TextFieldScrollKt" not in text_desc: raise SystemExit("Unexpected TextFieldScroll class descriptor: "+text_desc)
# Add an instance bridge on the synthetic lambda. It reads f$3 in its own
# low-register frame, so the shared invoke() method's register allocation stays untouched.
invoke_sig=".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
ia,ib,invoke_body=region(t,invoke_sig)
if invoke_body.count(".locals 65")!=1: raise SystemExit("Expected TextFieldScroll invoke locals=65 exactly once")
# The original invoke body reuses p0 as a ComposeUiNode setter. Preserve the
# lambda receiver in a fresh local and stage composer/int in adjacent registers.
invoke_body=invoke_body.replace(".locals 65",".locals 68",1)
invoke_body=invoke_body.replace(".locals 68",".locals 68\n    move-object/from16 v65, p0",1)
t=t[:ia]+invoke_body+t[ib:]
bridge_sig=".method public final renderAutoSegment(Landroidx/compose/runtime/GapComposer;I)V"
if bridge_sig in t: raise SystemExit("renderAutoSegment bridge already exists")
bridge = """
.method public final renderAutoSegment(Landroidx/compose/runtime/GapComposer;I)V
    .locals 1
    iget-object v0, p0, __TEXT_DESC__->f$3:Ljava/lang/Object;
    check-cast v0, Lkotlin/jvm/functions/Function1;
    invoke-static {v0, p1, p2}, Lcom/vlessforu/vpn/ui/components/ModeAutoSegment;->Content(Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V
    return-void
.end method
""".replace("__TEXT_DESC__", text_desc)
t += "\n" + bridge
if t.count("div-float/2addr v0, v6")!=1: raise SystemExit("Thumb width calculation anchor not unique")
t=t.replace("    const/high16 v6, 0x40000000    # 2.0f\n\n    .line 730\n    .line 731\n    div-float/2addr v0, v6",
            "    const/high16 v6, 0x40400000    # 3.0f\n\n    .line 730\n    .line 731\n    div-float/2addr v0, v6",1)
# Insert AUTO inside the Row, after the WHITE segment closes but before the Row closes.
end_seq="""    invoke-virtual {v5, v8}, Landroidx/compose/runtime/GapComposer;->end(Z)V

    .line 1683
    .line 1684
    .line 1685
    invoke-virtual {v5, v8}, Landroidx/compose/runtime/GapComposer;->end(Z)V

    .line 1686"""
if t.count(end_seq)!=1: raise SystemExit("Expected exact WHITE/Row closing sequence")
insert = """    invoke-virtual {v5, v8}, Landroidx/compose/runtime/GapComposer;->end(Z)V

    # Stage26: third equal-weight AUTO segment, still inside the original Row.
    const/16 v6, 0x30
    move-object/from16 v66, p1
    move/from16 v67, p2
    invoke-virtual/range {v65 .. v67}, __TEXT_DESC__->renderAutoSegment(Landroidx/compose/runtime/GapComposer;I)V

    .line 1686"""
insert=insert.replace("__TEXT_DESC__",text_desc)
t=t.replace(end_seq,insert,1)
text_path.write_text(t,encoding="utf-8")

# Assertions on exact intended geometry, row position, callback and backend.
bar=bar_path.read_text(encoding="utf-8")
_,_,switch=region(bar,sig)
assert "0x43780000" in switch and "0x43b40000" not in switch
assert "ModeSelectionStore;->isAutoMode()Z" in switch
t=text_path.read_text(encoding="utf-8")
assert "0x40400000    # 3.0f" in t
assert t.index("renderAutoSegment(Landroidx/compose/runtime/GapComposer;I)V") < t.index(":goto_19")
assert "ModeAutoSegment;->Content" in t
assert ".locals 68" in t
assert f"iget-object v0, p0, {text_desc}->f$3:Ljava/lang/Object;" in t
assert "renderAutoSegment(Landroidx/compose/runtime/GapComposer;I)V" in t
assert "invoke-virtual/range {v65 .. v67}" in t
assert "ModeAutoClick" in auto.read_text(encoding="utf-8")
assert "AUTO_MODE_ENABLED" in store.read_text(encoding="utf-8")
assert "ModeSelectionStore;->isAutoMode()Z" in region(filter_path.read_text(encoding="utf-8"),".method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z")[2]
print("STAGE26_THREE_MODE_OK: compact 248dp track; three equal clickable segments BLACK/WHITE/AUTO; thumb 1/3 and AUTO centered; AUTO bypasses subscription assignment filter")

# Stage26 build retry after fixing the smali bridge newline.
