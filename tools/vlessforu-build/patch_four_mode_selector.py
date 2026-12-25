#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])

def smali(relative):
    p = root / "smali" / relative
    if not p.is_file():
        raise SystemExit("Required smali file missing: " + str(p))
    return p

def region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Method not found: " + signature)
    return a, b + len(".end method"), src[a:b + len(".end method")]

def replace_method(path, signature, replacement):
    src = path.read_text(encoding="utf-8")
    a, b, old = region(src, signature)
    src = src[:a] + replacement + src[b:]
    path.write_text(src, encoding="utf-8")

# 1) Persist the last manual mode so Auto and WARP behave as selectable modes,
#    not independent switches that can become active at the same time.
store_path = smali("com/vlessforu/vpn/data/SubscriptionFilterStore.smali")
store = store_path.read_text(encoding="utf-8")

set_mode = """.method public static setMode(Ljava/lang/String;)V
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method"""
set_temp = """.method public static setTemporaryMode(Ljava/lang/String;)V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2
    const-string v1, "source_filter_previous_mode"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, p0}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method"""
get_mode = """.method public static getMode()Ljava/lang/String;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method"""
restore = """.method public static restorePreviousMode()V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/Prefs;->getMmkv()Lcom/tencent/mmkv/MMKV;
    move-result-object v0
    const-string v1, "source_filter_previous_mode"
    const-string v2, "legacy"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->decodeString(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2
    const-string v1, "source_filter_mode"
    invoke-virtual {v0, v1, v2}, Lcom/tencent/mmkv/MMKV;->encode(Ljava/lang/String;Ljava/lang/String;)Z
    return-void
.end method"""
a,b,_=region(store,".method public static setMode(Ljava/lang/String;)V")
store=store[:a]+set_mode+store[b:]
for sig,body in [
 (".method public static setTemporaryMode(Ljava/lang/String;)V",set_temp),
 (".method public static getMode()Ljava/lang/String;",get_mode),
 (".method public static restorePreviousMode()V",restore)
]:
    if sig in store:
        a,b,_=region(store,sig);store=store[:a]+body+store[b:]
    else: store+="\n"+body+"\n"
store_path.write_text(store,encoding="utf-8")

# 2) WARP availability is based on actual WARP profiles, not source enabled state.
warp_profile_path=smali("com/vlessforu/vpn/data/WarpProfile.smali")
warp_profile=warp_profile_path.read_text(encoding="utf-8")
if ".method public static hasAny()Z" not in warp_profile:
    warp_profile+="""
.method public static hasAny()Z
    .locals 7
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :warp_has_any_source_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :warp_has_any_false
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-static {v2}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v3
    if-eqz v3, :warp_has_any_source_loop
    invoke-interface {v3}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v4
    :warp_has_any_profile_loop
    invoke-interface {v4}, Ljava/util/Iterator;->hasNext()Z
    move-result v5
    if-eqz v5, :warp_has_any_source_loop
    invoke-interface {v4}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v5
    check-cast v5, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v5}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v6
    if-eqz v6, :warp_has_any_profile_loop
    const/4 v0, 0x1
    return v0
    :warp_has_any_false
    const/4 v0, 0x0
    return v0
.end method
"""
    warp_profile_path.write_text(warp_profile,encoding="utf-8")

# 3) WARP mode can scan WARP profiles even if their import source is disabled.
repo_path=smali("com/vlessforu/vpn/data/ServerRepository.smali")
repo_src=repo_path.read_text(encoding="utf-8")
sig=".method public static getAllSubscriptionServers()Ljava/util/List;"
a,b,body=region(repo_src,sig)
enabled_anchor="""    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z
    move-result v9
    if-eqz v9, :scan_sources_loop"""
enabled_patch="""    invoke-static {v3}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->isEnabled(Lcom/vpn/data/Subscription;)Z
    move-result v9
    if-nez v9, :vfu_source_scan_enabled
    if-eqz v8, :scan_sources_loop
    :vfu_source_scan_enabled"""
enabled_patch=enabled_patch.replace("Lcom/vpn/data/Subscription;","Lcom/vlessforu/vpn/data/Subscription;")
if "vfu_source_scan_enabled" not in body:
    if body.count(enabled_anchor)!=1: raise SystemExit("Enabled-source guard changed; refusing unsafe WARP bypass patch")
    body=body.replace(enabled_anchor,enabled_patch,1)
    repo_src=repo_src[:a]+body+repo_src[b:]
    repo_path.write_text(repo_src,encoding="utf-8")

# 4) WARP becomes a button and is locked without configs.
warp_ui_path=smali("com/vlessforu/vpn/ui/WarpModeToggle.smali")
warp_show=""".method public static final Show(Landroidx/compose/runtime/GapComposer;I)V
    .locals 9
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
    move-result v0
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v1
    if-eqz v1, :warp_mode_inactive
    const-string v2, "WARP • АКТИВЕН"
    goto :warp_mode_title_ready
    :warp_mode_inactive
    const-string v2, "WARP"
    :warp_mode_title_ready
    if-eqz v0, :warp_mode_no_configs
    const-string v3, "WireGuard / AmneziaWG"
    const/4 v5, 0x1
    goto :warp_mode_enabled_ready
    :warp_mode_no_configs
    const-string v3, "Нет конфигов WARP"
    const/4 v5, 0x0
    if-eqz v1, :warp_mode_enabled_ready
    const/4 v5, 0x1
    :warp_mode_enabled_ready
    new-instance v4, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
    invoke-direct {v4}, Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;-><init>()V
    move-object v6, p0
    const/16 v7, 0x30
    const/4 v8, 0x0
    invoke-static/range {v2 .. v8}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V
    return-void
.end method"""
replace_method(warp_ui_path,".method public static final Show(Landroidx/compose/runtime/GapComposer;I)V",warp_show)

# 5) Auto is a real mode; tapping it again restores the previous mode.
auto_ui_path=root / "smali/com/vlessforu/vpn/ui/AutoModeToggle.smali"
auto_ui=""".class public final Lcom/vlessforu/vpn/ui/AutoModeToggle;
.super Ljava/lang/Object;
.method public static final Show(Landroidx/compose/runtime/GapComposer;I)V
    .locals 9
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :auto_mode_inactive
    const-string v2, "AUTO • АКТИВЕН"
    goto :auto_mode_title_ready
    :auto_mode_inactive
    const-string v2, "AUTO"
    :auto_mode_title_ready
    const-string v3, "Все включённые источники; ЧС/БС заблокированы"
    new-instance v4, Lcom/vlessforu/vpn/ui/AutoModeToggleCallback;
    invoke-direct {v4}, Lcom/vlessforu/vpn/ui/AutoModeToggleCallback;-><init>()V
    const/4 v5, 0x1
    move-object v6, p0
    const/16 v7, 0x30
    const/4 v8, 0x0
    invoke-static/range {v2 .. v8}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V
    return-void
.end method
"""
auto_ui_path.write_text(auto_ui,encoding="utf-8")

# 6) WARP mode action toggles into/out of WARP; no config means no activation.
warp_callback_path=smali("com/vlessforu/vpn/ui/WarpModeToggleCallback.smali")
warp_callback=""".class public final Lcom/vlessforu/vpn/ui/WarpModeToggleCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method
.method public bridge synthetic invoke()Ljava/lang/Object;
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :warp_try_enable
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->restorePreviousMode()V
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    goto :warp_callback_done
    :warp_try_enable
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
    move-result v0
    if-eqz v0, :warp_callback_done
    const-string v0, "warp"
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setTemporaryMode(Ljava/lang/String;)V
    const/4 v0, 0x1
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    :warp_callback_done
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
warp_callback_path.write_text(warp_callback,encoding="utf-8")

auto_callback_path=root / "smali/com/vlessforu/vpn/ui/AutoModeToggleCallback.smali"
auto_callback=""".class public final Lcom/vlessforu/vpn/ui/AutoModeToggleCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method
.method public bridge synthetic invoke()Ljava/lang/Object;
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :auto_enter
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->restorePreviousMode()V
    goto :auto_disable_warp
    :auto_enter
    const-string v1, "warp"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :auto_save_mode
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->restorePreviousMode()V
    :auto_save_mode
    const-string v1, "auto"
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setTemporaryMode(Ljava/lang/String;)V
    :auto_disable_warp
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
"""
auto_callback_path.write_text(auto_callback,encoding="utf-8")

# 7) Guard the existing two-position switch: it cannot override Auto or WARP.
mode_filter_callback_path=root / "smali/com/vlessforu/vpn/ui/ModeFilterCallback.smali"
mode_filter_callback=""".class public final Lcom/vlessforu/vpn/ui/ModeFilterCallback;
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
    .locals 4
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->getMode()Ljava/lang/String;
    move-result-object v0
    const-string v1, "auto"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-nez v2, :mode_filter_blocked
    const-string v1, "warp"
    invoke-virtual {v1, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :mode_filter_apply
    :mode_filter_blocked
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :mode_filter_apply
    check-cast p1, Ljava/lang/Boolean;
    invoke-virtual {p1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v0
    if-eqz v0, :mode_filter_blacklist
    const-string v1, "whitelist"
    goto :mode_filter_save
    :mode_filter_blacklist
    const-string v1, "blacklist"
    :mode_filter_save
    invoke-static {v1}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ModeFilterCallback;->original:Lkotlin/jvm/functions/Function1;
    invoke-interface {v0, p1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    return-object v0
.end method
"""
mode_filter_callback_path.write_text(mode_filter_callback,encoding="utf-8")

# 8) Add Auto and WARP buttons above the original ЧС/БС switch.
mode_bar_path=smali("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
mode_bar=mode_bar_path.read_text(encoding="utf-8")
mode_bar_sig=".method public static final ModeBar(ZLkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/runtime/GapComposer;I)V"
ma,mb,mbody=region(mode_bar,mode_bar_sig)
old_call="invoke-static {p5, v9}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V"
new_call="""invoke-static {p5, v9}, Lcom/vlessforu/vpn/ui/AutoModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V
    invoke-static {p5, v9}, Lcom/vlessforu/vpn/ui/WarpModeToggle;->Show(Landroidx/compose/runtime/GapComposer;I)V"""
if "AutoModeToggle;->Show" not in mbody:
    if mbody.count(old_call)!=1: raise SystemExit("ModeBar WARP insertion point changed")
    mbody=mbody.replace(old_call,new_call,1)
    mode_bar=mode_bar[:ma]+mbody+mode_bar[mb:]
    mode_bar_path.write_text(mode_bar,encoding="utf-8")

# 9) Wrap the original Boolean callback without changing the Compose function signature.
server_card_path=smali("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
server_card=server_card_path.read_text(encoding="utf-8")
toggle_sig=".method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
ta,tb,tbody=region(server_card,toggle_sig)
original_move="    move-object/from16 v1, p1"
wrapped_move="""    move-object/from16 v2, p1
    new-instance v1, Lcom/vlessforu/vpn/ui/ModeFilterCallback;
    invoke-direct {v1, v2}, Lcom/vlessforu/vpn/ui/ModeFilterCallback;-><init>(Lkotlin/jvm/functions/Function1;)V"""
if "ModeFilterCallback;-><init>" not in tbody:
    if tbody.count(original_move)!=1: raise SystemExit("ModeToggleSwitch callback binding changed")
    tbody=tbody.replace(original_move,wrapped_move,1)
    server_card=server_card[:ta]+tbody+server_card[tb:]
    server_card_path.write_text(server_card,encoding="utf-8")

mode_bar=mode_bar_path.read_text(encoding="utf-8")
_,_,mbody=region(mode_bar,mode_bar_sig)
assert "AutoModeToggle;->Show" in mbody and "WarpModeToggle;->Show" in mbody
assert "ModeFilterCallback;-><init>" in server_card_path.read_text(encoding="utf-8")
assert "WarpProfile;->hasAny()Z" in warp_ui_path.read_text(encoding="utf-8")
assert "NavigationRow" in warp_ui_path.read_text(encoding="utf-8")
assert "SwitchRow" not in warp_ui_path.read_text(encoding="utf-8")
assert "source_filter_previous_mode" in store_path.read_text(encoding="utf-8")
repo_src=repo_path.read_text(encoding="utf-8")
_,_,pool=region(repo_src,".method public static getAllSubscriptionServers()Ljava/util/List;")
assert "vfu_source_scan_enabled" in pool
print("Four-mode selector installed: Auto, ЧС/БС, WARP; WARP is unavailable without a config and can bypass source toggles.")
