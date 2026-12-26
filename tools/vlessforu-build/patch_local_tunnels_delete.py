#!/usr/bin/env python3
"""Separate local tunnels from All Servers and add confirmed long-press deletion."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
dex_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find(rel):
    matches = [d / rel for d in dex_dirs if (d / rel).is_file()]
    if len(matches) != 1:
        raise SystemExit(f"Expected one {rel}, found {matches}")
    return matches[0]

def region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method: " + signature)
    return a, b + len(".end method"), src[a:b + len(".end method")]

# 1) The local source remains available as its own "Мои туннели" row,
# but its profiles are not duplicated into the aggregate "Все серверы" pool.
repo = find("com/vlessforu/vpn/data/ServerRepository.smali")
src = repo.read_text(encoding="utf-8")
sig = ".method public static getAllSubscriptionServers()Ljava/util/List;"
a, b, body = region(src, sig)
if "local_tunnels_excluded_from_all" not in body:
    cast = re.search(r"(?m)^([ \t]*check-cast (v\d+), Lcom/vlessforu/vpn/data/Subscription;)\s*$", body)
    if not cast:
        raise SystemExit("All-servers source iteration cast changed")
    loop = re.search(r"(?m)^([ \t]*(:[A-Za-z0-9_.$-]+))\s*\n[ \t]*invoke-interface \{v\d+\}, Ljava/util/Iterator;->hasNext\(\)Z", body)
    if not loop:
        raise SystemExit("All-servers source loop label changed")
    source_reg = cast.group(2)
    loop_label = loop.group(2).strip()
    local_guard = (
        f"    # local_tunnels_excluded_from_all: My Tunnels remains a separate source.\n"
        f"    invoke-virtual {{{source_reg}}}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z\n"
        f"    move-result v9\n"
        f"    if-nez v9, {loop_label}\n"
    )
    insertion = cast.group(1) + "\n" + local_guard
    body = body[:cast.start()] + insertion + body[cast.end():]
    src = src[:a] + body + src[b:]
    repo.write_text(src, encoding="utf-8")
else:
    if "isLocal()Z" not in body or "local_tunnels_excluded_from_all" not in body:
        raise SystemExit("Local-source exclusion marker exists without its guard")

# 2) The local row is a selectable source, not a per-subscription on/off switch.
server_card = find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src = server_card.read_text(encoding="utf-8")
sig = ".method public static final SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = region(src, sig)
toggle_match = re.search(r"(?m)^([ \t]*invoke-static \{[^}]+\}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->showCompact\(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;\)V)$", body)
if "vfu_local_tunnel_no_toggle" not in body:
    if not toggle_match:
        raise SystemExit("Subscription-row toggle insertion point changed")
    guard = (
        "    move-object/from16 v0, p0\n"
        "    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z\n"
        "    move-result v0\n"
        "    if-nez v0, :vfu_local_tunnel_no_toggle\n"
        + toggle_match.group(1) + "\n"
        "    :vfu_local_tunnel_no_toggle"
    )
    body = body[:toggle_match.start()] + guard + body[toggle_match.end():]
    src = src[:a] + body + src[b:]
    server_card.write_text(src, encoding="utf-8")

# 3) "Мои туннели" is always available; its removed switch must not leave an
# old saved OFF flag silently disabling the source.
scan_store = find("com/vlessforu/vpn/data/SubscriptionScanStore.smali")
store_src = scan_store.read_text(encoding="utf-8")
store_sig = ".method public static isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z"
sa, sb, store_body = region(store_src, store_sig)
local_enabled_guard = """    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v0
    if-eqz v0, :vfu_local_enabled_flag
    const/4 v0, 0x1
    return v0
    :vfu_local_enabled_flag"""
if "vfu_local_enabled_flag" not in store_body:
    locals_line = "    .locals 4"
    if store_body.count(locals_line) != 1:
        raise SystemExit("SubscriptionScanStore.isEnabled register layout changed")
    store_body = store_body.replace(locals_line, locals_line + "\n" + local_enabled_guard, 1)
    store_src = store_src[:sa] + store_body + store_src[sb:]
    scan_store.write_text(store_src, encoding="utf-8")

# 4) Build the local-tunnel delete action menu without changing remote-card taps.
# 4) Confirmed deletion of a profile from the LOCAL / "Мои туннели" source.
# The same profile ID is used by the local store and by the displayed card.
helper = root / "smali/com/vlessforu/vpn/ui/ServerCardDelete.smali"
helper.parent.mkdir(parents=True, exist_ok=True)
helper.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDelete;
.super Ljava/lang/Object;

.method public static isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    .locals 7
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :check_local_tunnel_store
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v1
    goto :delete_check_list_ready
    :check_local_tunnel_store
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v1
    :delete_check_list_ready
    if-eqz v1, :delete_check_no
    invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v2
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v3
    :delete_check_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4
    if-eqz v4, :delete_check_no
    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v4}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v2, v5}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :delete_check_loop
    const/4 v0, 0x1
    return v0
    :delete_check_no
    const/4 v0, 0x0
    return v0
.end method

.method public static showMenu(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)V
    .locals 3
    new-instance v0, Landroid/app/AlertDialog$Builder;
    invoke-direct {v0, p0}, Landroid/app/AlertDialog$Builder;-><init>(Landroid/content/Context;)V
    const-string v1, "Действия с туннелем"
    invoke-virtual {v0, v1}, Landroid/app/AlertDialog$Builder;->setTitle(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;
    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardMenuOpen;
    invoke-direct {v1, p2}, Lcom/vlessforu/vpn/ui/ServerCardMenuOpen;-><init>(Lkotlin/jvm/functions/Function0;)V
    const-string v2, "Открыть список серверов"
    invoke-virtual {v0, v2, v1}, Landroid/app/AlertDialog$Builder;->setPositiveButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;
    invoke-direct {v1, p0, p1}, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    const-string v2, "Удалить"
    invoke-virtual {v0, v2, v1}, Landroid/app/AlertDialog$Builder;->setNeutralButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    const-string v2, "Отмена"
    const/4 v1, 0x0
    invoke-virtual {v0, v2, v1}, Landroid/app/AlertDialog$Builder;->setNegativeButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    invoke-virtual {v0}, Landroid/app/AlertDialog$Builder;->show()Landroid/app/AlertDialog;
    return-void
.end method

.method public static confirm(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 3
    new-instance v0, Landroid/app/AlertDialog$Builder;
    invoke-direct {v0, p0}, Landroid/app/AlertDialog$Builder;-><init>(Landroid/content/Context;)V
    const-string v1, "Удалить этот туннель из «Мои туннели»?"
    invoke-virtual {v0, v1}, Landroid/app/AlertDialog$Builder;->setMessage(Ljava/lang/CharSequence;)Landroid/app/AlertDialog$Builder;
    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;
    invoke-direct {v1, p0, p1}, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    const-string v2, "Удалить"
    invoke-virtual {v0, v2, v1}, Landroid/app/AlertDialog$Builder;->setPositiveButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    const-string v2, "Отмена"
    const/4 v1, 0x0
    invoke-virtual {v0, v2, v1}, Landroid/app/AlertDialog$Builder;->setNegativeButton(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;
    invoke-virtual {v0}, Landroid/app/AlertDialog$Builder;->show()Landroid/app/AlertDialog;
    return-void
.end method

.method public static deleteLocal(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 10
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v9
    if-eqz v9, :delete_local_load_normal
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v1
    goto :delete_local_list_ready
    :delete_local_load_normal
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v1
    :delete_local_list_ready
    if-eqz v1, :delete_local_not_found
    new-instance v2, Ljava/util/ArrayList;
    invoke-interface {v1}, Ljava/util/List;->size()I
    move-result v3
    invoke-direct {v2, v3}, Ljava/util/ArrayList;-><init>(I)V
    invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v3
    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v4
    const/4 v5, 0x0
    :delete_local_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v6
    if-eqz v6, :delete_local_done
    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v6
    check-cast v6, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v7
    invoke-virtual {v4, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v7
    if-eqz v7, :delete_local_keep
    const/4 v5, 0x1
    goto :delete_local_loop
    :delete_local_keep
    invoke-interface {v2, v6}, Ljava/util/List;->add(Ljava/lang/Object;)Z
    goto :delete_local_loop
    :delete_local_done
    if-eqz v5, :delete_local_not_found
    if-eqz v9, :delete_local_persist_normal
    invoke-static {v2}, Lcom/vlessforu/vpn/data/WarpProfile;->saveSeparate(Ljava/util/List;)V
    goto :delete_local_rebuild
    :delete_local_persist_normal
    invoke-static {v0, v2}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V
    :delete_local_rebuild
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    const-string v8, "Туннель удалён"
    goto :delete_local_toast
    :delete_local_not_found
    const-string v8, "Сервер не найден в «Мои туннели»"
    :delete_local_toast
    const/4 v9, 0x0
    invoke-static {p0, v8, v9}, Landroid/widget/Toast;->makeText(Landroid/content/Context;Ljava/lang/CharSequence;I)Landroid/widget/Toast;
    move-result-object v9
    invoke-virtual {v9}, Landroid/widget/Toast;->show()V
    return-void
.end method
""", encoding="utf-8")

callback = root / "smali/com/vlessforu/vpn/ui/ServerCardDeleteConfirm.smali"
callback.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;
.super Ljava/lang/Object;
.implements Landroid/content/DialogInterface$OnClickListener;
.field private final context:Landroid/content/Context;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;

.method public constructor <init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    return-void
.end method

.method public onClick(Landroid/content/DialogInterface;I)V
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;->context:Landroid/content/Context;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteConfirm;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->deleteLocal(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    return-void
.end method
""", encoding="utf-8")

menu_click = root / "smali/com/vlessforu/vpn/ui/ServerCardMenuClick.smali"
menu_click.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardMenuClick;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;

.method public static wrap(Landroidx/compose/runtime/GapComposer;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)Lkotlin/jvm/functions/Function0;
    .locals 2
    sget-object v0, Landroidx/compose/ui/platform/AndroidCompositionLocals_androidKt;->LocalContext:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {p0, v0}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;
    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;
    invoke-direct {v1, v0, p1, p2}, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)V
    return-object v1
.end method
.field private final context:Landroid/content/Context;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;
.field private final originalClick:Lkotlin/jvm/functions/Function0;

.method public constructor <init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    iput-object p3, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->originalClick:Lkotlin/jvm/functions/Function0;
    return-void
.end method

.method public invoke()Ljava/lang/Object;
    .locals 4
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v1
    if-eqz v1, :server_card_menu_open_original
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->context:Landroid/content/Context;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    iget-object v2, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->originalClick:Lkotlin/jvm/functions/Function0;
    invoke-static {v0, v1, v2}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->showMenu(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)V
    goto :server_card_menu_done
    :server_card_menu_open_original
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->originalClick:Lkotlin/jvm/functions/Function0;
    invoke-interface {v0}, Lkotlin/jvm/functions/Function0;->invoke()Ljava/lang/Object;
    :server_card_menu_done
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

menu_open = root / "smali/com/vlessforu/vpn/ui/ServerCardMenuOpen.smali"
menu_open.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardMenuOpen;
.super Ljava/lang/Object;
.implements Landroid/content/DialogInterface$OnClickListener;
.field private final originalClick:Lkotlin/jvm/functions/Function0;

.method public constructor <init>(Lkotlin/jvm/functions/Function0;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuOpen;->originalClick:Lkotlin/jvm/functions/Function0;
    return-void
.end method

.method public onClick(Landroid/content/DialogInterface;I)V
    .locals 1
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuOpen;->originalClick:Lkotlin/jvm/functions/Function0;
    invoke-interface {v0}, Lkotlin/jvm/functions/Function0;->invoke()Ljava/lang/Object;
    return-void
.end method
""", encoding="utf-8")

menu_delete = root / "smali/com/vlessforu/vpn/ui/ServerCardMenuDelete.smali"
menu_delete.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;
.super Ljava/lang/Object;
.implements Landroid/content/DialogInterface$OnClickListener;
.field private final context:Landroid/content/Context;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;

.method public constructor <init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    return-void
.end method

.method public onClick(Landroid/content/DialogInterface;I)V
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;->context:Landroid/content/Context;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardMenuDelete;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->confirm(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    return-void
.end method
""", encoding="utf-8")

# 4) Keep normal taps unchanged for remote profiles. For a profile stored in
# "Мои туннели" (or the dedicated WARP store while WARP mode is active), show
# a small action menu with Open Server List and Delete.
card_sig = ".method public static final ServerCard(Lcom/vlessforu/vpn/core/ServerProfile;ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = region(src, card_sig)
marker = "    move-object/from16 v13, p2"
if "ServerCardMenuClick;-><init>" not in body:
    if body.count(marker) != 1:
        raise SystemExit("ServerCard original click callback register changed")
    wrapper = """    invoke-static {v8, v1, v13}, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->wrap(Landroidx/compose/runtime/GapComposer;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;)Lkotlin/jvm/functions/Function0;
    move-result-object v13"""
    body = body.replace(marker, marker + "\n" + wrapper, 1)
    src = src[:a] + body + src[b:]
    server_card.write_text(src, encoding="utf-8")
    debug_lines = server_card.read_text(encoding="utf-8").splitlines()
    debug_at = next(i for i, line in enumerate(debug_lines) if "ServerCardMenuClick;->wrap" in line)
    print("SERVER_CARD_DELETE_MENU_REGISTER_CONTEXT:")
    print("\\n".join(f"{i+1}: {debug_lines[i]}" for i in range(max(0, debug_at-8), min(len(debug_lines), debug_at+5))))

# Static postconditions.
repo_text = repo.read_text(encoding="utf-8")
_, _, aggregate = region(repo_text, ".method public static getAllSubscriptionServers()Ljava/util/List;")
if "local_tunnels_excluded_from_all" not in aggregate:
    raise SystemExit("Local tunnels are not excluded from All Servers")
card_text = server_card.read_text(encoding="utf-8")
_, _, row = region(card_text, ".method public static final SubscriptionRow(")
if "vfu_local_tunnel_no_toggle" not in row:
    raise SystemExit("Local tunnel row still has an on/off switch")
store_text = scan_store.read_text(encoding="utf-8")
_, _, enabled_body = region(store_text, ".method public static isEnabled(Lcom/vlessforu/vpn/data/Subscription;)Z")
if "vfu_local_enabled_flag" not in enabled_body:
    raise SystemExit("My Tunnels can still be disabled by an old saved flag")
_, _, card = region(card_text, card_sig)
if "ServerCardMenuClick;->wrap" not in card:
    raise SystemExit("Server card delete menu is not wired")
print("Local tunnels are a separate always-available source; All Servers excludes local profiles; local tunnel cards open a native action menu with confirmed deletion.")
