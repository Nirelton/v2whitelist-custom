#!/usr/bin/env python3
"""Stage 23: extend the existing BLACK/WHITE segmented switch with AUTO."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1]).resolve()
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

def find(rel):
    hits = [d / rel for d in dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f"Expected one {rel}, found {hits}")
    return hits[0]

def method(src, sig):
    a = src.find(sig)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + sig)
    return a, b, src[a:b]

# Persistent, Compose-observable AUTO state.
auto_store = r'''.class public final Lcom/vlessforu/vpn/data/AutoModeStore;
.super Ljava/lang/Object;
.field private static final autoState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;

.method static constructor <clinit>()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_auto_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    invoke-static {v0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v0
    invoke-static {v0}, Landroidx/compose/runtime/Updater;->mutableStateOf$default(Ljava/lang/Object;)Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    move-result-object v0
    sput-object v0, Lcom/vlessforu/vpn/data/AutoModeStore;->autoState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    return-void
.end method

.method public static isEnabled()Z
    .locals 2
    sget-object v0, Lcom/vlessforu/vpn/data/AutoModeStore;->autoState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->getValue()Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Ljava/lang/Boolean;
    invoke-virtual {v0}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    return v0
.end method

.method public static setEnabled(Z)V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_auto_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encodeBool(Ljava/lang/String;Z)Z
    sget-object v0, Lcom/vlessforu/vpn/data/AutoModeStore;->autoState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-virtual {v0, v1}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
    return-void
.end method
'''
p = root / "smali/com/vlessforu/vpn/data/AutoModeStore.smali"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(auto_store, encoding="utf-8")

# BLACK/WHITE clear AUTO; AUTO selects the existing WHITE Boolean to trigger
# the normal VPN mode update, then turns on its independent persisted flag.
mode_callback = r'''.class public final Lcom/vlessforu/vpn/ui/ModeFilterCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final original:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ModeFilterCallback;->original:Lkotlin/jvm/functions/Function1;
    return-void
.end method
.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/AutoModeStore;->setEnabled(Z)V
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ModeFilterCallback;->original:Lkotlin/jvm/functions/Function1;
    invoke-interface {v0, p1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    return-object v0
.end method
'''
p = root / "smali/com/vlessforu/vpn/ui/ModeFilterCallback.smali"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(mode_callback, encoding="utf-8")

auto_click = r'''.class public final Lcom/vlessforu/vpn/ui/AutoModeClick;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final callback:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/AutoModeClick;->callback:Lkotlin/jvm/functions/Function1;
    return-void
.end method
.method public bridge synthetic invoke()Ljava/lang/Object;
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/AutoModeClick;->callback:Lkotlin/jvm/functions/Function1;
    sget-object v1, Ljava/lang/Boolean;->TRUE:Ljava/lang/Boolean;
    invoke-interface {v0, v1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    const/4 v0, 0x1
    invoke-static {v0}, Lcom/vlessforu/vpn/data/AutoModeStore;->setEnabled(Z)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
'''
p = root / "smali/com/vlessforu/vpn/ui/AutoModeClick.smali"
p.write_text(auto_click, encoding="utf-8")

# Extend the existing switch, preserving its original Boolean callback contract.
mode_path = find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
mode = mode_path.read_text(encoding="utf-8")
sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = method(mode, sig)
old = "    move-object/from16 v1, p1"
new = """    move-object/from16 v2, p1
    new-instance v1, Lcom/vlessforu/vpn/ui/ModeFilterCallback;
    invoke-direct {v1, v2}, Lcom/vlessforu/vpn/ui/ModeFilterCallback;-><init>(Lkotlin/jvm/functions/Function1;)V"""
if body.count(old) != 1:
    raise SystemExit("ModeToggleSwitch callback anchor changed")
body = body.replace(old, new, 1)
target_start = body.find("    const/high16 v8, 0x3f800000")
target_end = body.find("    :goto_3", target_start)
if target_start < 0 or target_end < 0:
    raise SystemExit("ModeToggleSwitch animation target anchor changed")
replacement_target = """    const/high16 v8, 0x3f800000    # 1.0f
    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v2
    if-eqz v2, :vfu_not_auto_target
    const/high16 v2, 0x40000000    # 2.0f
    goto :goto_3
    :vfu_not_auto_target
    if-eqz v0, :cond_3
    move v2, v8
    goto :goto_3
    :cond_3
    const/4 v2, 0x0
"""
body = body[:target_start] + replacement_target + body[target_end:]
old_width = "const/high16 v4, 0x43780000    # 248.0f"
if body.count(old_width) != 1:
    raise SystemExit("ModeToggleSwitch width anchor changed")
body = body.replace(old_width, "const/high16 v4, 0x43b40000    # 360.0f", 1)
mode = mode[:a] + body + mode[b:]
mode_path.write_text(mode, encoding="utf-8")

# Reuse the original WHITE segment's exact Compose styling to create AUTO as
# the third weighted child. Its active state and callback are the only changes.
text_path = find("androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali")
t = text_path.read_text(encoding="utf-8")
div_at = t.find("    div-float/2addr v0, v6")
width_at = t.rfind("    const/high16 v6, 0x40000000", 0, div_at)
if div_at < 0 or width_at < 0:
    raise SystemExit("Slider width division anchor changed")
t = t[:width_at] + t[width_at:].replace(
    "    const/high16 v6, 0x40000000",
    "    const/high16 v6, 0x40400000", 1
)

black_anchor = "    if-nez v2, :cond_18"
if t.count(black_anchor) != 1:
    raise SystemExit("BLACK selected-state anchor changed")
t = t.replace(black_anchor, """    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v0
    if-nez v0, :cond_18
    if-nez v2, :cond_18""", 1)

start = t.index("    if-eqz v27, :cond_1f")
end = t.index("    :goto_19", start)
block = t[start:end]

white_select = "    if-eqz v27, :cond_1f"
white_weight = "    if-eqz v27, :cond_25"
if t.count(white_select) != 1 or t.count(white_weight) != 1:
    raise SystemExit("WHITE selected-state anchors changed")
t = t.replace(white_select, """    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v0
    if-nez v0, :cond_1f
    if-eqz v27, :cond_1f""", 1)
t = t.replace(white_weight, """    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v0
    if-nez v0, :cond_25
    if-eqz v27, :cond_25""", 1)

if block.count("    goto :goto_19") != 1:
    raise SystemExit("WHITE segment join shape changed")
t = t[:start] + t[start:end].replace(
    "    goto :goto_19", "    goto :vfu_auto_segment_start", 1
) + t[end:]

labels = re.findall(r"^\s*(:[A-Za-z0-9_]+)\s*$", block, re.M)
rename = {label: ":vfu_auto" + label[1:] for label in labels}
auto_block = block
for old_label, new_label in sorted(rename.items(), key=lambda x: -len(x[0])):
    auto_block = auto_block.replace(old_label, new_label)

auto_block = auto_block.replace('"whitelist_text_color"', '"auto_text_color"')
text_call = "    invoke-static/range {v42 .. v64}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk"
if auto_block.count(text_call) != 1:
    raise SystemExit("AUTO label Text call anchor changed")
auto_block = auto_block.replace(text_call, '    const-string v42, "AUTO"\n' + text_call, 1)

cb_start = auto_block.find("    new-instance v12, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;")
cb_invoke = "    invoke-direct {v12, v3, v7, v4}, Landroidx/compose/material3/CheckboxKt$$ExternalSyntheticLambda0;-><init>(ZLkotlin/jvm/functions/Function1;I)V"
cb_end = auto_block.find(cb_invoke, cb_start)
if cb_start < 0 or cb_end < 0:
    raise SystemExit("WHITE click callback anchor changed")
cb_end += len(cb_invoke)
new_cb = """    new-instance v12, Lcom/vlessforu/vpn/ui/AutoModeClick;
    invoke-direct {v12, v7}, Lcom/vlessforu/vpn/ui/AutoModeClick;-><init>(Lkotlin/jvm/functions/Function1;)V"""
auto_block = auto_block[:cb_start] + new_cb + auto_block[cb_end:]

insert = """    :vfu_auto_segment_start
    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v27
""" + auto_block
join = "    :goto_19"
if t.count(join) != 1:
    raise SystemExit("Mode switch Row join label changed")
t = t.replace(join, insert + "\n" + join, 1)
text_path.write_text(t, encoding="utf-8")

# AUTO includes all enabled sources, independent of their BLACK/WHITE assignment.
filter_path = find("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
f = filter_path.read_text(encoding="utf-8")
fsig = ".method public static shouldInclude(Lcom/vlessforu/vpn/data/Subscription;)Z"
fa, fb, fbod = method(f, fsig)
if "AutoModeStore;->isEnabled()Z" not in fbod:
    marker = "    .locals 5"
    if marker not in fbod:
        raise SystemExit("SubscriptionFilterStore locals anchor changed")
    fbod = fbod.replace(marker, marker + """\n    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v0
    if-eqz v0, :vfu_auto_filter_normal
    const/4 v0, 0x1
    return v0
    :vfu_auto_filter_normal""", 1)
    f = f[:fa] + fbod + f[fb:]
    filter_path.write_text(f, encoding="utf-8")

# Builtin's whitelist-only LTE preference is bypassed in AUTO, so its full set
# joins the same pool as the enabled regular subscriptions.
builtin_path = find("com/vlessforu/vpn/data/BuiltinScanFilter.smali")
builtin = builtin_path.read_text(encoding="utf-8")
bsig = ".method public static apply(Ljava/util/List;Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;"
ba, bb, bbod = method(builtin, bsig)
if "AutoModeStore;->isEnabled()Z" not in bbod:
    marker = "    .locals 8"
    if marker not in bbod:
        raise SystemExit("BuiltinScanFilter locals anchor changed")
    bbod = bbod.replace(marker, marker + """\n    invoke-static {}, Lcom/vlessforu/vpn/data/AutoModeStore;->isEnabled()Z
    move-result v0
    if-eqz v0, :vfu_auto_builtin_normal
    return-object p0
    :vfu_auto_builtin_normal""", 1)
    builtin = builtin[:ba] + bbod + builtin[bb:]
    builtin_path.write_text(builtin, encoding="utf-8")

# One-step increase in the existing DNS/Google probe semaphore, capped at 10.
# The APK baseline can carry 6, 8 or 9 permits depending on the exact retained
# VlessForU build; identify the SemaphoreImpl initializer rather than guessing.
tester = find("com/vlessforu/vpn/servers/ServerTester.smali")
s = tester.read_text(encoding="utf-8")
clinit = ".method static constructor <clinit>()V"
ca, cb, cbody = method(s, clinit)
sem_start = cbody.find("new-instance v0, Lkotlinx/coroutines/sync/SemaphoreImpl;")
sem_end = cbody.find("invoke-direct {v0, v1}, Lkotlinx/coroutines/sync/SemaphoreAndMutexImpl;-><init>(I)V", sem_start)
if sem_start < 0 or sem_end < 0:
    raise SystemExit("ServerTester native semaphore initializer changed")
sem_block = cbody[sem_start:sem_end]
m = re.search(r"const/(?:4|16) v1, 0x([0-9a-f]+)", sem_block)
if not m:
    raise SystemExit("ServerTester native semaphore permit value not found")
old_permits = int(m.group(1), 16)
if old_permits < 1 or old_permits > 10:
    raise SystemExit(f"Unexpected native probe permit count: {old_permits}")
probe_permits = min(old_permits + 1, 10)
permit_opcode = "4" if probe_permits <= 7 else "16"
probe_expected = f"const/{permit_opcode} v1, 0x{probe_permits:x}"
sem_block = sem_block[:m.start()] + probe_expected + sem_block[m.end():]
cbody = cbody[:sem_start] + sem_block + cbody[sem_end:]
s = s[:ca] + cbody + s[cb:]
tester.write_text(s, encoding="utf-8")

# Static postflight checks.
mode = mode_path.read_text(encoding="utf-8")
_, _, toggle = method(mode, sig)
assert "AutoModeStore;->isEnabled()Z" in toggle and "0x43b40000" in toggle
assert "ModeFilterCallback;-><init>" in toggle
assert t.count("LayoutWeightElement;-><init>(FZ)V") >= 3
assert 'const-string v42, "AUTO"' in t and "auto_text_color" in t
assert "AutoModeClick;-><init>" in t and "0x40400000" in t
f = filter_path.read_text(encoding="utf-8")
_, _, fbod = method(f, fsig)
assert "AutoModeStore;->isEnabled()Z" in fbod and "return v0" in fbod
builtin = builtin_path.read_text(encoding="utf-8")
_, _, bbod = method(builtin, bsig)
assert "AutoModeStore;->isEnabled()Z" in bbod and "return-object p0" in bbod
s = tester.read_text(encoding="utf-8")
_, _, cbody = method(s, clinit)
assert probe_expected in cbody
print(f"STAGE23_AUTO_MODE_OK: original switch extended to BLACK/WHITE/AUTO; AUTO scans all enabled sources; builtin LTE preference bypassed only in AUTO; native probe permits {old_permits}->{probe_permits}")
