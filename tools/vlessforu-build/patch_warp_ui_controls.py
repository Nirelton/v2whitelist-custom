#!/usr/bin/env python3
"""Move WARP to a labelled row and block conflicting selector taps while WARP is active."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected smali file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def write(p, data):
    p.write_text(data, encoding="utf-8")

# Restore the original filter row and its add-subscription button.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
mode_call = "    invoke-static {v5, p0, v7, p2, v4}, Lcom/vlessforu/vpn/ui/components/ServerCardKt;->ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
inline_warp = """    invoke-static {p2, v4}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V
    sget-object v7, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
""" + mode_call
if inline_warp in s:
    if s.count(inline_warp) != 2:
        raise SystemExit("Unexpected number of inline WARP switch insertions")
    s = s.replace(inline_warp, mode_call)
elif s.count(mode_call) != 2:
    raise SystemExit("Original blacklist/whitelist switch callsites changed")

# The earlier compact layout changed the wide Box measure policy into a Row,
# which allowed the extra inline control to collide with the + button. Restore it.
wide_row = """    sget-object p3, Landroidx/compose/foundation/layout/OffsetKt;->Center:Landroidx/compose/foundation/layout/FlowRowOverflow;
    sget-object v8, Landroidx/compose/ui/Alignment$Companion;->CenterVertically:Landroidx/compose/ui/BiasAlignment$Vertical;
    const/16 v9, 0x36
    invoke-static {p3, v8, p2, v9}, Landroidx/compose/foundation/layout/RowKt;->rowMeasurePolicy(Landroidx/compose/foundation/layout/Arrangement$Horizontal;Landroidx/compose/ui/BiasAlignment$Vertical;Landroidx/compose/runtime/GapComposer;I)Landroidx/compose/foundation/layout/RowMeasurePolicy;
    move-result-object p3"""
wide_box = """    sget-object p3, Landroidx/compose/ui/Alignment$Companion;->Center:Landroidx/compose/ui/BiasAlignment;
    invoke-static {p3, v4}, Landroidx/compose/foundation/layout/BoxKt;->maybeCachedBoxMeasurePolicy(Landroidx/compose/ui/BiasAlignment;Z)Landroidx/compose/ui/layout/MeasurePolicy;
    move-result-object p3"""
if wide_row in s:
    if s.count(wide_row) != 1:
        raise SystemExit("Wide layout Row replacement is not unique")
    s = s.replace(wide_row, wide_box, 1)
elif wide_box not in s:
    raise SystemExit("Neither patched Row nor original wide Box layout was found")
add_button_count = s.count("ModeBarKt;->AddSubscriptionButton")
if add_button_count < 3:
    raise SystemExit(f"Expected original add-subscription button callsites, found {add_button_count}")
if "WarpModeToggle;->Show" in s:
    raise SystemExit("WARP control remains embedded in the horizontal filter row")
write(p, s)

# Restore the original width of Blacklist/Whitelist; the narrow width was only
# introduced to make room for the incorrectly embedded WARP control.
p, s = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
mode_sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a = s.find(mode_sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeToggleSwitch method missing")
body = s[a:b]
if "const/high16 v4, 0x43160000" in body:
    body = body.replace("const/high16 v4, 0x43160000", "const/high16 v4, 0x43780000", 1)
elif "const/high16 v4, 0x43780000" not in body:
    raise SystemExit("Original Blacklist/Whitelist width could not be restored")
s = s[:a] + body + s[b:]
write(p, s)

# Put WARP in its own full-width labelled row, above the original filter controls.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
mode_sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a = s.find(mode_sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeBar composable missing")
body = s[a:b]
box_call = "    invoke-static {v4, v9, v8, p5, v6}, Landroidx/compose/foundation/layout/OffsetKt;->BoxWithConstraints(Landroidx/compose/ui/Modifier;Landroidx/compose/ui/Alignment;Landroidx/compose/runtime/internal/ComposableLambdaImpl;Landroidx/compose/runtime/GapComposer;I)V"
if "WarpModeToggle;->Show" not in body:
    if body.count(box_call) != 1:
        raise SystemExit("ModeBar BoxWithConstraints insertion point changed")
    show = """    const/16 v9, 0x30
    invoke-static {p5, v9}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V
    const/4 v9, 0x0
""" + box_call
    body = body.replace(box_call, show, 1)
    s = s[:a] + body + s[b:]
write(p, s)

# Give the separate switch a state-aware caption so it cannot be confused with
# the Blacklist/Whitelist selector.
p, s = read("com/vlessforu/vpn/ui/WarpModeToggle.smali")
show_sig = ".method public static final Show(Landroidx/compose/runtime/GapComposer;I)V"
a = s.find(show_sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("WarpModeToggle.Show method missing")
show = """.method public static final Show(Landroidx/compose/runtime/GapComposer;I)V
 .locals 10
 const-string v2, "WARP / VPN"
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v4
 if-eqz v4, :warp_mode_vpn_label
 const-string v3, "WARP ВКЛЮЧЁН · только WireGuard / AmneziaWG"
 goto :warp_mode_label_ready
 :warp_mode_vpn_label
 const-string v3, "VPN ВКЛЮЧЁН · обычные VPN-подписки"
 :warp_mode_label_ready
 new-instance v5, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
 invoke-direct {v5}, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;-><init>()V
 const/4 v6, 0x1
 move-object v7, p0
 move v8, p1
 const/4 v9, 0x0
 invoke-static/range {v2 .. v9}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V
 return-void
.end method"""
s = s[:a] + show + s[b + len(".end method"):]
write(p, s)

# Block changes of active subscription (including the synthetic All Servers row)
# while WARP is selected. The special refresh-all action remains usable.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
normal_anchor = "    :normal_subscription_selection\n"
normal_guard = """    :normal_subscription_selection
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v8
    if-eqz v8, :warp_subscription_tap_allowed
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :warp_subscription_tap_allowed
"""
if "warp_subscription_tap_allowed" not in s:
    if s.count(normal_anchor) != 1:
        raise SystemExit("Subscription selector click-handler anchor changed")
    s = s.replace(normal_anchor, normal_guard, 1)
write(p, s)

# Block Blacklist/Whitelist changes at the shared click handler, not just visually.
# The default packed-switch branch (classId 9) is the mode-selector callback.
p, s = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
dispatch = "    packed-switch v1, :pswitch_data_0\n"
filter_guard = dispatch + """    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v6
    if-eqz v6, :warp_filter_tap_allowed
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :warp_filter_tap_allowed
"""
if "warp_filter_tap_allowed" not in s:
    if s.count(dispatch) != 1:
        raise SystemExit("Blacklist/Whitelist click-handler dispatch changed")
    s = s.replace(dispatch, filter_guard, 1)
write(p, s)

# Final static checks.
p, layout = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
if layout.count("ModeBarKt;->AddSubscriptionButton") < 3:
    raise SystemExit("Add-subscription (+) callsites are missing")
if "WarpModeToggle;->Show" in layout:
    raise SystemExit("WARP is still embedded in the filter/button row")
if "BoxKt;->maybeCachedBoxMeasurePolicy" not in layout:
    raise SystemExit("Original Box layout was not restored")
p, mode_layout = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
if mode_layout.count("WarpModeToggle;->Show") != 1:
    raise SystemExit("Separate WARP caption row was not installed")
p, mode_layout = read("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
if "warp_subscription_tap_allowed" not in mode_layout or "warp_filter_tap_allowed" not in mode_layout:
    raise SystemExit("WARP mode click guards are missing")
p, mode_layout = read("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
toggle_sig = ".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a = mode_layout.find(toggle_sig)
b = mode_layout.find(".end method", a)
if a < 0 or b < 0 or "const/high16 v4, 0x43780000" not in mode_layout[a:b]:
    raise SystemExit("Original Blacklist/Whitelist width was not restored")

print("WARP is now a separate labelled row; original filter row and + button layout restored; subscription and filter taps are blocked while WARP is active.")
