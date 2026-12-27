#!/usr/bin/env python3
"""Extend the original ModeToggleSwitch in place to four persisted modes."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing required smali: " + rel)
    return p, p.read_text(encoding="utf-8")

def write(path, data):
    path.write_text(data, encoding="utf-8")

# The subscription scenario patcher creates this store but only exposes setMode().
# Add the getter and paired manual/global setter required by the original selector.
store_matches = list(root.glob("smali*/com/vlessforu/vpn/data/SubscriptionFilterStore.smali"))
if len(store_matches) != 1:
    raise SystemExit(f"Expected one SubscriptionFilterStore, found {len(store_matches)}")
store_path = store_matches[0]
store_text = store_path.read_text(encoding="utf-8")
if ".method public static getMode()Ljava/lang/String;" not in store_text:
    store_text += r"""

.method public static getMode()Ljava/lang/String;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method
"""
if ".method public static setManualMode(Ljava/lang/String;)V" not in store_text:
    store_text += r"""

.method public static setManualMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_manual_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method
"""
if ".method public static setMode(Ljava/lang/String;)V" not in store_text:
    raise SystemExit("SubscriptionFilterStore.setMode is missing")
store_path.write_text(store_text, encoding="utf-8")

def replace_method(source, signature, replacement):
    start = source.find(signature)
    if start < 0:
        raise SystemExit("Required method missing: " + signature)
    end = source.find(".end method", start)
    if end < 0:
        raise SystemExit("Method terminator missing: " + signature)
    end += len(".end method")
    return source[:start] + replacement + source[end:]

# The mode is persisted in the existing source-filter store and observed by Compose.
mode_state = r""".class public final Lcom/vlessforu/vpn/data/ModeState;
.super Ljava/lang/Object;

.field private static final state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;

.method static constructor <clinit>()V
    .locals 5
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0

    const-string v1, "warp"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_check_blacklist
    const/4 v0, 0x0
    goto :mode_state_init

    :mode_check_blacklist
    const-string v1, "blacklist"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_check_whitelist
    const/4 v0, 0x1
    goto :mode_state_init

    :mode_check_whitelist
    const-string v1, "whitelist"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_check_auto
    const/4 v0, 0x2
    goto :mode_state_init

    :mode_check_auto
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_legacy
    const/4 v0, 0x3
    goto :mode_state_init

    :mode_legacy
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :mode_legacy_filter
    const/4 v0, 0x0
    goto :mode_state_init

    :mode_legacy_filter
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "cached_is_whitelist_mode"
    const/4 v2, 0x0
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
    move-result v0
    if-eqz v0, :mode_legacy_blacklist
    const/4 v0, 0x2
    goto :mode_state_init
    :mode_legacy_blacklist
    const/4 v0, 0x1

    :mode_state_init
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v4
    if-eqz v0, :mode_initial_warp
    if-eqz v4, :mode_initial_ready
    const/4 v4, 0x0
    goto :mode_initial_sync
    :mode_initial_warp
    if-nez v4, :mode_initial_ready
    const/4 v4, 0x1
    :mode_initial_sync
    invoke-static {v4}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    :mode_initial_ready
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
    .locals 4
    if-ltz p0, :mode_clamp_zero
    const/4 v0, 0x3
    if-gt p0, v0, :mode_clamp_three
    goto :mode_value_ready
    :mode_clamp_zero
    const/4 p0, 0x0
    goto :mode_value_ready
    :mode_clamp_three
    const/4 p0, 0x3
    :mode_value_ready

    if-eqz p0, :mode_value_warp
    const/4 v0, 0x1
    if-ne p0, v0, :mode_value_whitelist
    const-string v1, "blacklist"
    goto :mode_store
    :mode_value_whitelist
    const/4 v0, 0x2
    if-ne p0, v0, :mode_value_auto
    const-string v1, "whitelist"
    goto :mode_store
    :mode_value_auto
    const-string v1, "auto"
    goto :mode_store
    :mode_value_warp
    const-string v1, "warp"

    :mode_store
    # Auto and WARP change the active mode without overwriting the last manual
    # Blacklist/Whitelist preference. Only manual modes update both stored keys.
    if-eqz p0, :mode_store_active_only
    const/4 v0, 0x3
    if-ne p0, v0, :mode_store_manual
    :mode_store_active_only
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    goto :mode_store_done
    :mode_store_manual
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
    :mode_store_done
    if-eqz p0, :mode_enable_warp
    const/4 v0, 0x0
    goto :mode_warp_ready
    :mode_enable_warp
    const/4 v0, 0x1
    :mode_warp_ready
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V

    invoke-static {p0}, Ljava/lang/Integer;->valueOf(I)Ljava/lang/Integer;
    move-result-object v0
    sget-object v1, Lcom/vlessforu/vpn/data/ModeState;->state:Landroidx/compose/runtime/ParcelableSnapshotMutableState;
    invoke-virtual {v1, v0}, Landroidx/compose/runtime/ParcelableSnapshotMutableState;->setValue(Ljava/lang/Object;)V
    return-void
.end method
"""
p = smali / "com/vlessforu/vpn/data/ModeState.smali"
write(p, mode_state)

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
    check-cast p1, Ljava/lang/Integer;
    invoke-virtual {p1}, Ljava/lang/Integer;->intValue()I
    move-result v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
p = smali / "com/vlessforu/vpn/ui/ModeSelectCallback.smali"
write(p, callback)

# Keep the original public Compose entry point and its original ModeBar callsites.
# Its content is now the four-segment implementation compiled against the APK's
# exact Compose 1.11.4 runtime. The original binary renderer is not duplicated.
p, s = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
helper_matches = list(root.glob("smali*/com/vlessforu/vpn/ui/components/ModeSwitchHelperKt.smali"))
if len(helper_matches) != 1:
    raise SystemExit(f"Expected one compiled ModeSwitchHelperKt, found {len(helper_matches)}")
helper_text = helper_matches[0].read_text(encoding="utf-8")

# R8 in the stock APK removes Kotlin value-class constructor bridges that are
# only referenced by the separately compiled helper. Dp.constructor-impl(F)F
# is an identity conversion; inline it as a register move before merging the
# helper into the already-minified APK. Leaving this bridge call causes a
# runtime NoSuchMethodError during ModeSwitchHelperKt class initialization.
def inline_stripped_dp_constructor(source):
    pattern = re.compile(
        r"(?m)^(\s*)invoke-static(?:/range)? \{([^}]+)\}, "
        r"Landroidx/compose/ui/unit/Dp;->constructor-impl\(F\)F\s*\n"
        r"\s*move-result(?:-object)? (v\d+|p\d+)\s*$"
    )
    def replace(match):
        regs = [item.strip() for item in match.group(2).split(",")]
        if len(regs) != 1:
            raise SystemExit("Unexpected Dp constructor register layout")
        return f"{match.group(1)}move {match.group(3)}, {regs[0]}"
    patched, count = pattern.subn(replace, source)
    if "Landroidx/compose/ui/unit/Dp;->constructor-impl(F)F" in patched:
        raise SystemExit("Unpatched Dp.constructor-impl reference remains in helper")
    if count == 0:
        if "Landroidx/compose/ui/unit/Dp;->constructor-impl(F)F" in source:
            raise SystemExit("Dp constructor reference remains but its register pattern changed")
        print("Dp constructor bridge already normalized before selector patch.")
        return source
    print(f"Inlined {count} stripped Dp constructor bridge(s) as identity moves.")
    return patched

helper_text = inline_stripped_dp_constructor(helper_text)
helper_matches[0].write_text(helper_text, encoding="utf-8")
helper_signature = re.search(
    r"(?m)^\.method public static final FourModeSwitchContent\(ILkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;(Landroidx/compose/runtime/(?:GapComposer|Composer);)I\)V$",
    helper_text,
)
if not helper_signature:
    raise SystemExit("FourModeSwitchContent Compose ABI was not found")
helper_composer = helper_signature.group(1)
replacement = f""".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V
    .locals 3
    invoke-static {{}}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v0
    new-instance v1, Lcom/vlessforu/vpn/ui/ModeSelectCallback;
    invoke-direct {{v1}}, Lcom/vlessforu/vpn/ui/ModeSelectCallback;-><init>()V
    const/4 v2, 0x0
    invoke-static {{v0, v1, p2, p3, v2}}, Lcom/vlessforu/vpn/ui/components/ModeSwitchHelperKt;->FourModeSwitchContent(ILkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;{helper_composer}I)V
    return-void
.end method"""
s = replace_method(s, sig, replacement)
write(p, s)

# Remove the separate WARP/Auto rows. WARP is now one of the four original-selector
# positions; all subscription controls and the adjacent + button remain untouched.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeBar composable not found")
body = s[a:b]
body, warp_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    body,
)
body, auto_count = re.subn(
    r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/AutoModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n",
    "",
    body,
)
if "WarpModeToggle;->Show" in body or "AutoModeToggle;->Show" in body:
    raise SystemExit("Separate WARP/Auto row remains in ModeBar")
s = s[:a] + body + s[b:]
write(p, s)

# Fail closed on accidental UI duplication or a lost original selector callsite.
p, layout = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
if layout.count("ServerCardKt;->ModeToggleSwitch") != 2:
    raise SystemExit("Original ModeToggleSwitch callsites were changed")
if "WarpModeToggle;->Show" in layout or "AutoModeToggle;->Show" in layout:
    raise SystemExit("Separate mode row remains in responsive layout")
p, selector = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
a = selector.find(sig := ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V")
b = selector.find(".end method", a)
if a < 0 or b < 0 or "ModeSwitchHelperKt;->FourModeSwitchContent" not in selector[a:b]:
    raise SystemExit("Original selector was not extended with the four-mode renderer")
print(f"Original ModeToggleSwitch extended; separate WARP/Auto rows removed (WARP calls: {warp_count}, Auto calls: {auto_count}).")
