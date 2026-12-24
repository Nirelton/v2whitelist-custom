#!/usr/bin/env python3
"""UI cleanup, version correction, and virtual all-servers subscription."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
smali = root / "smali"

def get(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected smali file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def put(p, s):
    p.write_text(s, encoding="utf-8")

def replace_method(source, signature, replacement):
    start = source.find(signature)
    if start < 0:
        raise SystemExit("Method not found: " + signature)
    end = source.find(".end method", start)
    if end < 0:
        raise SystemExit("Method terminator missing: " + signature)
    end += len(".end method")
    return source[:start] + replacement + source[end:]

# Remove every Telegram promotion entry point. The protocol's Telegram routing
# support remains intact; only promotional UI is disabled.
p, s = get("com/vlessforu/vpn/ui/MainActivityKt.smali")
sig = ".method public static final TelegramChannelButton(Lkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
if sig in s and ".locals 0\n    return-void\n.end method" not in s[s.find(sig):s.find(".end method",s.find(sig))+11]:
    s = replace_method(s, sig, sig + "\n    .locals 0\n    return-void\n.end method")
put(p, s)

p, s = get("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final TelegramPromoDialog(ZLkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
if sig in s:
    s = replace_method(s, sig, sig + "\n    .locals 0\n    return-void\n.end method")
put(p, s)

# App UI version must not keep reporting the upstream 2.1.1 release.
p, s = get("com/vlessforu/vpn/core/AppUpdateManager.smali")
sig = ".method public static getCurrentVersion()Ljava/lang/String;"
replacement = """.method public static getCurrentVersion()Ljava/lang/String;
    .locals 1
    const-string v0, "3.1.1"
    return-object v0
.end method"""
s = replace_method(s, sig, replacement)
put(p, s)

# Keep the semantic version used by update comparisons separate from the
# short custom build label rendered in the app UI.
if "getDisplayVersion()Ljava/lang/String;" not in s:
    s += """
.method public static getDisplayVersion()Ljava/lang/String;
    .locals 1
    const-string v0, "3.1.c"
    return-object v0
.end method
"""
    put(p, s)

patched_ui_version_calls = 0
for modebar in root.glob("smali*/com/vlessforu/vpn/ui/components/ModeBarKt.smali"):
    data = modebar.read_text(encoding="utf-8")
    data, count = re.subn(
        r"invoke-static \{\}, Lcom/vlessforu/vpn/core/AppUpdateManager;->getCurrentVersion\(\)Ljava/lang/String;",
        "invoke-static {}, Lcom/vlessforu/vpn/core/AppUpdateManager;->getDisplayVersion()Ljava/lang/String;",
        data,
    )
    if count:
        modebar.write_text(data, encoding="utf-8")
        patched_ui_version_calls += count
if patched_ui_version_calls < 1:
    raise SystemExit("No main UI version display call was patched")

# Synthetic subscription is presentation-only; it is never inserted into
# SubscriptionStore or persisted to MMKV.
helper = smali / "com/vlessforu/vpn/data/PhantomSubscription.smali"
helper.parent.mkdir(parents=True, exist_ok=True)
helper.write_text(r""".class public final Lcom/vlessforu/vpn/data/PhantomSubscription;
.super Ljava/lang/Object;

.method public static withAllServers(Ljava/util/List;)Ljava/util/List;
    .locals 13

    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->size()I
    move-result v1

    new-instance v2, Lcom/vlessforu/vpn/data/Subscription;
    const-string v3, "__all_servers__"
    const-string v4, "Все серверы"
    const-string v5, ""
    sget-object v6, Lcom/vlessforu/vpn/data/SubscriptionKind;->BUILTIN:Lcom/vlessforu/vpn/data/SubscriptionKind;
    const-wide/16 v7, 0x0
    move v9, v1
    const/4 v10, 0x0
    const/4 v11, 0x0
    invoke-static {}, Ljava/util/Collections;->emptyList()Ljava/util/List;
    move-result-object v12
    invoke-direct/range {v2 .. v12}, Lcom/vlessforu/vpn/data/Subscription;-><init>(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Lcom/vlessforu/vpn/data/SubscriptionKind;JILcom/vlessforu/vpn/happ/SubscriptionUserInfo;ZLjava/util/List;)V

    new-instance v3, Ljava/util/ArrayList;
    invoke-interface {p0}, Ljava/util/List;->size()I
    move-result v4
    add-int/lit8 v4, v4, 0x1
    invoke-direct {v3, v4}, Ljava/util/ArrayList;-><init>(I)V
    const/4 v4, 0x0
    invoke-virtual {v3, v4, v2}, Ljava/util/ArrayList;->add(ILjava/lang/Object;)V
    invoke-virtual {v3, p0}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    return-object v3
.end method
""", encoding="utf-8")

# Prepend the phantom row in the existing subscription sheet and mark it active
# while the aggregate scan source is selected.
p, s = get("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
sig = ".method public static final SubscriptionsSheet(Landroidx/compose/material3/SheetState;Ljava/util/List;Ljava/lang/String;IZLcom/vlessforu/vpn/happ/DeviceProfile;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function3;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function2;Lkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
if sig not in s:
    raise SystemExit("SubscriptionsSheet signature changed")
start = s.find(sig)
pos = s.find("\n", s.find(".locals", start))
if pos < 0:
    raise SystemExit("SubscriptionsSheet locals declaration missing")
insert = """
    invoke-static/range {p1 .. p1}, Lcom/vlessforu/vpn/data/PhantomSubscription;->withAllServers(Ljava/util/List;)Ljava/util/List;
    move-result-object p1
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :phantom_subscription_not_active
    const-string p2, "__all_servers__"
    :phantom_subscription_not_active
"""
# Idempotent: insert only once.
if "PhantomSubscription;->withAllServers" not in s[start:s.find(".end method",start)]:
    s = s[:pos+1] + insert + s[pos+1:]
put(p, s)

# Selecting the phantom row enables the aggregate source; selecting any real
# subscription returns to normal single-subscription mode.
p, s = get("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
anchor = """    check-cast v6, Ljava/lang/String;

    .line 353"""
inject = """    check-cast v6, Ljava/lang/String;
    const-string v7, "__all_servers__"
    invoke-virtual {v6, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v7
    if-eqz v7, :phantom_real_subscription
    const/4 v7, 0x1
    invoke-static {v7}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
    invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->resetServerChoice()V
    invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->testPingAll()V
    invoke-virtual {v1, v0}, Lcom/vlessforu/vpn/ui/MainViewModel;->reconnectIfConnected(Landroid/content/Context;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :phantom_real_subscription
    const/4 v7, 0x0
    invoke-static {v7}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V

    .line 353"""
if "phantom_real_subscription" not in s:
    if anchor not in s:
        raise SystemExit("Subscription selection anchor changed")
    s = s.replace(anchor, inject, 1)
put(p, s)

print(f"Telegram promos disabled; VFU launcher label is applied by the identity patch; UI version set to 3.1.c ({patched_ui_version_calls} UI call(s)); technical version is 3.1.1; virtual all-servers subscription added.")
