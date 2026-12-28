#!/usr/bin/env python3
"""Route the stock selector entry point to one native four-segment Compose row."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"
helper = root / "smali/com/vlessforu/vpn/ui/components/ModeSwitchHelperKt.smali"
if not helper.is_file():
    raise SystemExit("FAIL: compiled native Compose selector helper is missing")
helper_text = helper.read_text(encoding="utf-8")
helper_signatures = [
    ".method public static final FourModeSwitchContent(IZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V",
    ".method public static final FourModeSwitchContent(IZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/Composer;I)V",
]
helper_signature = next((sig for sig in helper_signatures if sig in helper_text), None)
if helper_signature is None:
    found = [line.strip() for line in helper_text.splitlines()
             if "FourModeSwitchContent" in line and line.lstrip().startswith(".method")]
    raise SystemExit("FAIL: compiled Compose helper ABI is unsupported; found=" + repr(found))

# The stock app runtime uses GapComposer as a concrete class, not Composer.
# Normalize the helper's generated parameter descriptors to the app ABI.
# D8 emits companion/synthetic helper classes as separate Smali files.
# Normalize the Composer descriptor across the entire generated helper family,
# not only the top-level composable, otherwise the final APK retains a mixed ABI.
helper_family = sorted(helper.parent.glob("ModeSwitchHelperKt*.smali"))
if not helper_family:
    raise SystemExit("FAIL: compiled Compose helper family is missing")
for helper_file in helper_family:
    text = helper_file.read_text(encoding="utf-8")
    text = text.replace("Landroidx/compose/runtime/Composer;", "Landroidx/compose/runtime/GapComposer;")
    helper_file.write_text(text, encoding="utf-8")
remaining = [
    str(path) for path in helper_family
    if "Landroidx/compose/runtime/Composer;" in path.read_text(encoding="utf-8")
]
if remaining:
    raise SystemExit("FAIL: incompatible Composer descriptors remain in helper family: " + repr(remaining))
helper_text = helper.read_text(encoding="utf-8")
composer_type = "Landroidx/compose/runtime/GapComposer;"
card = smali / "com/vlessforu/vpn/ui/components/ServerCardKt.smali"
source = card.read_text(encoding="utf-8")
signature = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
start = source.find(signature)
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("FAIL: original ModeToggleSwitch entry point not found")
end += len(".end method")

method = """.method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V
    .locals 6
    # Keep the original callback for the app's established BLACK/WHITE path.
    invoke-static {p1}, Lcom/vlessforu/vpn/data/ModeState;->setOriginalCallback(Lkotlin/jvm/functions/Function1;)V

    # Read the single snapshot-backed mode state on every recomposition.
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v0
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
    move-result v1
    new-instance v2, Lcom/vlessforu/vpn/ui/ModeSelectCallback;
    invoke-direct {v2}, Lcom/vlessforu/vpn/ui/ModeSelectCallback;-><init>()V
    move-object/from16 v3, p2
    move-object/from16 v4, p3
    move/from16 v5, p4
    invoke-static/range {v0 .. v5}, Lcom/vlessforu/vpn/ui/components/ModeSwitchHelperKt;->FourModeSwitchContent(IZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;{COMPOSER_TYPE}I)V
    return-void
.end method"""
method = method.replace("{COMPOSER_TYPE}", composer_type)
source = source[:start] + method + source[end:]
card.write_text(source, encoding="utf-8")

callback = r""".class public final Lcom/vlessforu/vpn/ui/ModeSelectCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    check-cast p1, Ljava/lang/Integer;
    invoke-virtual {p1}, Ljava/lang/Integer;->intValue()I
    move-result v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyMode(I)V
    invoke-static {v0}, Ljava/lang/Integer;->toString(I)Ljava/lang/String;
    move-result-object v1
    const-string v0, "VFU_MODE"
    invoke-static {v0, v1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I
    sget-object v1, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v1
.end method
"""
(smali / "com/vlessforu/vpn/ui/ModeSelectCallback.smali").write_text(callback, encoding="utf-8")

if "ModeSwitchHelperKt;->FourModeSwitchContent(IZLkotlin/jvm/functions/Function1;" not in card.read_text(encoding="utf-8"):
    raise SystemExit("FAIL: native four-mode Compose row is not wired into the selector")
if "ModeState;->setOriginalCallback" not in card.read_text(encoding="utf-8"):
    raise SystemExit("FAIL: original BLACK/WHITE callback was not preserved")
if "ModeState;->applyMode(I)V" not in callback:
    raise SystemExit("FAIL: segment callback does not apply the selected mode")
print("PASS: selector entry point uses one native four-segment Compose Row; mode state is shared; original network callback is preserved.")
