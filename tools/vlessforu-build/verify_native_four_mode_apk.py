#!/usr/bin/env python3
"""Verify the final signed APK's four-mode Compose wiring after Apktool re-decode."""
from pathlib import Path
import sys

root = Path(sys.argv[1])

def one(rel):
    matches = sorted(root.glob("smali*/" + rel))
    if len(matches) != 1:
        raise SystemExit(f"FAIL: expected one {rel}, found {len(matches)}: {matches}")
    return matches[0].read_text(encoding="utf-8")

card = one("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
state = one("com/vlessforu/vpn/data/ModeState.smali")
callback = one("com/vlessforu/vpn/ui/ModeSelectCallback.smali")
store = one("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
network = one("com/vlessforu/vpn/net/NetworkProbe.smali")
helper_files = sorted(root.glob("smali*/com/vlessforu/vpn/ui/components/ModeSwitchHelperKt*.smali"))
if not helper_files:
    raise SystemExit("FAIL: compiled Compose helper classes are missing")
helper = "\n".join(p.read_text(encoding="utf-8") for p in helper_files)
helper_source = Path("tools/vlessforu-build/mode-switch-helper/helper/src/main/kotlin/com/vlessforu/vpn/ui/components/ModeSwitchHelper.kt").read_text(encoding="utf-8")
action = one("com/vlessforu/vpn/ui/ModeSelectAction.smali")
metadata = (root / "apktool.yml").read_text(encoding="utf-8")

checks = [
    ("selector reads persisted mode", "ModeState;->getMode()I" in card),
    ("selector calls native four-segment Compose row", "ModeSwitchHelperKt;->FourModeSwitchContent(IZLkotlin/jvm/functions/Function1;" in card),
    ("selector passes WARP availability", "WarpProfile;->hasAny()Z" in card),
    ("original BLACK/WHITE callback is captured", "ModeState;->setOriginalCallback" in card and "invoke-static {p1}" in card),
    ("callback applies direct mode index", "ModeState;->applyMode(I)V" in callback),
    ("callback is not cyclic", "ModeState;->nextMode()V" not in callback),
    ("state applies BLACK/WHITE through original callback", "ModeState;->applyLegacyMode(Z)V" in state),
    ("AUTO clears manual network override", "NetworkProbe;->clearManualOverride()V" in state and "clearManualOverride()V" in network),
    ("mode state is persisted", "SubscriptionFilterStore;->setMode(Ljava/lang/String;)V" in state),
    ("WARP engine is wired", "WarpMode;->setEnabled(Z)V" in state),
    ("server pool is rebuilt", "ServerRepository;->rebuildScanPool()V" in state),
    ("connected VPN is reselected and reconnected", "MainViewModel;->reconnectIfConnected" in state and "MainViewModel;->resetServerChoice()V" in state),
    ("all four labels are in the native helper", all(f'"{x}"' in helper for x in ("WARP", "BLACK", "WHITE", "AUTO"))),
    ("helper contains equal-width centered Layout segments", "Layout(" in helper_source and "baseWidth = width / selectorLabels.size" in helper_source and "placeable.place(baseWidth * index, (height - placeable.height) / 2)" in helper_source and "TextAlign.Center" in helper_source and "Box(" not in helper_source),
    ("helper uses target Material3 Text ABI", "TextKt;->Text-Nvy7gAk" in helper),
    ("helper uses target PointerInputEventHandler overload", "pointerInput" in helper and "detectTapGestures" in helper and "PointerInputEventHandler" in helper_source and "Landroidx/compose/ui/input/pointer/PointerInputEventHandler;" in helper),
    ("helper does not depend on stripped Dp inline constructor", "Dp;->constructor-impl" not in helper),
    ("helper does not depend on stripped TextUnit inline constructor", "TextUnit;->constructor-impl" not in helper),
    ("helper ABI uses the app GapComposer type", "Landroidx/compose/runtime/GapComposer;I)V" in helper and "Landroidx/compose/runtime/Composer;" not in helper),
    ("missing-WARP fallback is installed", "restorePreviousMode()V" in store),
    ("persisted mode getter is installed", "getMode()Ljava/lang/String;" in store),
    ("legacy action class remains callable", "ModeState;->applyMode(I)V" in action),
    ("UI version is unchanged", "versionName: 3.1.1" in metadata),
    ("version code is unchanged", "versionCode: 311" in metadata),
]
failed = []
for name, ok in checks:
    print(("PASS: " if ok else "FAIL: ") + name)
    if not ok:
        failed.append(name)
if failed:
    raise SystemExit("Final APK invariant failures: " + "; ".join(failed))
print(f"PASS: {len(checks)} final APK invariants verified.")
