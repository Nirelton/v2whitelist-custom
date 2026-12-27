#!/usr/bin/env python3
"""Replace the separate Auto/WARP rows and binary filter switch with one four-mode selector."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing required smali: " + rel)
    return p, p.read_text(encoding="utf-8")

def write(p, data):
    p.write_text(data, encoding="utf-8")


# The selector needs a getter matching the persisted source_filter_mode value.
# SubscriptionFilterStore previously exposed setMode()/shouldInclude() only;
# calling getMode() without adding it compiles but crashes on first composition.
store = smali / "com/vlessforu/vpn/data/SubscriptionFilterStore.smali"
if not store.exists():
    raise SystemExit("SubscriptionFilterStore.smali is missing")
store_text = store.read_text(encoding="utf-8")
get_mode = r"""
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
if ".method public static getMode()Ljava/lang/String;" not in store_text:
    store.write_text(store_text + "\\n" + get_mode, encoding="utf-8")
elif "source_filter_mode" not in store_text:
    raise SystemExit("SubscriptionFilterStore.getMode exists but does not read source_filter_mode")

# A single callback cycles in the exact requested order. The existing SwitchRow
# supplies the original app styling and position; its boolean is only a visual
# indicator, while the title carries the actual four-state selection.
callback = r""".class public final Lcom/vlessforu/vpn/ui/FourModeSelectorCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final original:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
 .locals 0
 iput-object p1, p0, Lcom/vlessforu/vpn/ui/FourModeSelectorCallback;->original:Lkotlin/jvm/functions/Function1;
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
 .locals 5
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
 move-result-object v0
 const-string v1, "legacy"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_current_ready
 invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
 move-result-object v2
 const-string v3, "cached_is_whitelist_mode"
 const/4 v4, 0x0
 invoke-virtual {v2, v3, v4}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
 move-result v2
 if-eqz v2, :four_mode_legacy_blacklist
 const-string v0, "whitelist"
 goto :four_mode_current_ready
 :four_mode_legacy_blacklist
 const-string v0, "blacklist"
 :four_mode_current_ready
 const-string v1, "warp"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_from_blacklist
 const-string v1, "blacklist"
 goto :four_mode_apply
 :four_mode_from_blacklist
 const-string v1, "blacklist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_from_whitelist
 const-string v1, "whitelist"
 goto :four_mode_apply
 :four_mode_from_whitelist
 const-string v1, "whitelist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_from_auto
 const-string v1, "auto"
 goto :four_mode_apply
 :four_mode_from_auto
 const-string v1, "auto"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_enter_warp
 const-string v1, "warp"
 goto :four_mode_apply
 :four_mode_enter_warp
 const-string v1, "warp"
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
 move-result v2
 if-eqz v2, :four_mode_no_warp
 goto :four_mode_apply
 :four_mode_no_warp
 const-string v1, "blacklist"
 :four_mode_apply
 invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
 const-string v2, "warp"
 invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
 const-string v2, "whitelist"
 invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 invoke-static {v2}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
 move-result-object v2
 iget-object v3, p0, Lcom/vlessforu/vpn/ui/FourModeSelectorCallback;->original:Lkotlin/jvm/functions/Function1;
 invoke-interface {v3, v2}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
 move-result-object v0
 return-object v0
.end method
"""
(smali / "com/vlessforu/vpn/ui/FourModeSelectorCallback.smali").write_text(callback, encoding="utf-8")

# The later separate-WARP-store patcher still normalizes these legacy callback
# classes. Keep compatible stubs present even though the unified selector no
# longer wires either legacy callback into the UI.
(smali / "com/vlessforu/vpn/ui/AutoModeToggleCallback.smali").write_text(r""".class public final Lcom/vlessforu/vpn/ui/AutoModeToggleCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.method public constructor <init>()V
 .locals 0
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public bridge synthetic invoke()Ljava/lang/Object;
 .locals 1
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 return-object v0
.end method
""", encoding="utf-8")
(smali / "com/vlessforu/vpn/ui/ModeFilterCallback.smali").write_text(r""".class public final Lcom/vlessforu/vpn/ui/ModeFilterCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final original:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
 .locals 0
 iput-object p1, p0, Lcom/vlessforu/vpn/ui/ModeFilterCallback;->original:Lkotlin/jvm/functions/Function1;
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public bridge synthetic invoke(Ljava/lang/Object;)Ljava/lang/Object;
 .locals 1
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 return-object v0
.end method
""", encoding="utf-8")


# WARP availability helper: search imported source subscriptions for an actual
# WireGuard/AmneziaWG profile. This is intentionally independent of current mode.
warp_profile = smali / "com/vlessforu/vpn/data/WarpProfile.smali"
warp_text = warp_profile.read_text(encoding="utf-8")
if ".method public static hasAny()Z" not in warp_text:
    warp_text += r"""
.method public static hasAny()Z
 .locals 7
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
 move-result-object v0
 if-eqz v0, :four_mode_warp_scan_sources
 invoke-interface {v0}, Ljava/util/List;->isEmpty()Z
 move-result v1
 if-eqz v1, :four_mode_warp_found
 :four_mode_warp_scan_sources
 invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
 move-result-object v0
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v1
 :four_mode_warp_source_loop
 invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
 move-result v2
 if-eqz v2, :four_mode_warp_none
 invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v2
 check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
 invoke-static {v2}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
 move-result-object v3
 if-eqz v3, :four_mode_warp_source_loop
 invoke-interface {v3}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v4
 :four_mode_warp_profile_loop
 invoke-interface {v4}, Ljava/util/Iterator;->hasNext()Z
 move-result v5
 if-eqz v5, :four_mode_warp_source_loop
 invoke-interface {v4}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v5
 check-cast v5, Lcom/vlessforu/vpn/core/ServerProfile;
 invoke-static {v5}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v6
 if-eqz v6, :four_mode_warp_profile_loop
 const/4 v0, 0x1
 return v0
 :four_mode_warp_found
 const/4 v0, 0x1
 return v0
 :four_mode_warp_none
 const/4 v0, 0x0
 return v0
.end method
"""
    warp_profile.write_text(warp_text, encoding="utf-8")


selector = r""".class public final Lcom/vlessforu/vpn/ui/FourModeSelector;
.super Ljava/lang/Object;
.method public static final Show(Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V
 .locals 10
 invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
 move-result-object v0
 const-string v1, "legacy"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_label_ready
 invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
 move-result-object v2
 const-string v3, "cached_is_whitelist_mode"
 const/4 v4, 0x0
 invoke-virtual {v2, v3, v4}, Lcom/tencent/mmkv/MMKV;->decodeBool(Ljava/lang/String;Z)Z
 move-result v2
 if-eqz v2, :four_mode_label_blacklist
 const-string v0, "whitelist"
 goto :four_mode_label_ready
 :four_mode_label_blacklist
 const-string v0, "blacklist"
 :four_mode_label_ready
 const-string v1, "warp"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_check_blacklist
 const-string v2, "РЕЖИМ: WARP"
 goto :four_mode_title_ready
 :four_mode_check_blacklist
 const-string v1, "blacklist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_check_whitelist
 const-string v2, "РЕЖИМ: Blacklist"
 goto :four_mode_title_ready
 :four_mode_check_whitelist
 const-string v1, "whitelist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v2
 if-eqz v2, :four_mode_auto
 const-string v2, "РЕЖИМ: Whitelist"
 goto :four_mode_title_ready
 :four_mode_auto
 const-string v2, "РЕЖИМ: Auto"
 :four_mode_title_ready
 const-string v3, "WARP → Blacklist → Whitelist → Auto"
 new-instance v5, Lcom/vlessforu/vpn/ui/FourModeSelectorCallback;
 invoke-direct {v5, p0}, Lcom/vlessforu/vpn/ui/FourModeSelectorCallback;-><init>(Lkotlin/jvm/functions/Function1;)V
 const/4 v4, 0x1
 const-string v1, "blacklist"
 invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v6
 if-nez v6, :four_mode_visual_ready
 const/4 v4, 0x0
 :four_mode_visual_ready
 const/4 v6, 0x1
 move-object v7, p1
 move v8, p2
 const/4 v9, 0x0
 invoke-static/range {v2 .. v9}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SwitchRow(Ljava/lang/String;Ljava/lang/String;ZLkotlin/jvm/functions/Function1;ZLandroidx/compose/runtime/GapComposer;II)V
 return-void
.end method
"""
(smali / "com/vlessforu/vpn/ui/FourModeSelector.smali").write_text(selector, encoding="utf-8")

# Remove the separate Auto and WARP rows from ModeBar. They are replaced by the
# one selector at the original Blacklist/Whitelist switch location.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
mode_sig = ".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
a = s.find(mode_sig); b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ModeBar method not found")
body = s[a:b]
import re
body, n_auto = re.subn(r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/AutoModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n", "", body)
body, n_warp = re.subn(r"(?m)^\s*invoke-static \{p5, v9\}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show\(Landroidx/compose/runtime/GapComposer;I\)V\s*\n", "", body)
# Baseline may have only WARP row; Auto is not required to exist.
s = s[:a] + body + s[b:]
write(p, s)

# Replace both responsive-layout call sites of the original binary selector with
# the single four-mode selector. The + button and surrounding layout are untouched.
p, s = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
old = "    invoke-static {v5, p0, v7, p2, v4}, Lcom/vlessforu/vpn/ui/components/ServerCardKt;->ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
new = "    invoke-static {p0, p2, v4}, Lcom/vlessforu/vpn/ui/FourModeSelector;->Show(Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V"
if "FourModeSelector;->Show" not in s:
    if s.count(old) != 2:
        raise SystemExit("Expected exactly two original selector call sites; found " + str(s.count(old)))
    s = s.replace(old, new)
write(p, s)

# Fail closed: one selector, no separate Auto/WARP rows in ModeBar, original + buttons intact.
mode = (smali / "com/vlessforu/vpn/ui/components/ModeBarKt.smali").read_text(encoding="utf-8")
layout = (smali / "com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali").read_text(encoding="utf-8")
assert "AutoModeToggle;->Show" not in mode and "WarpModeToggle;->Show" not in mode
assert "FourModeSelector;->Show" in layout
assert layout.count("FourModeSelector;->Show") == 2
assert layout.count("ModeBarKt;->AddSubscriptionButton") >= 3
assert ".method public static hasAny()Z" in (smali / "com/vlessforu/vpn/data/WarpProfile.smali").read_text(encoding="utf-8")
print("Four-mode selector installed in the original selector position; standalone Auto/WARP rows removed.")
