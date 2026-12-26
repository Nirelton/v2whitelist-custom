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
    return a, b + len(".end method"), src[a:b]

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
toggle = "invoke-static {v2, v7}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->showCompact(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V"
guard = """    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
    move-result v0
    if-nez v0, :vfu_local_tunnel_no_toggle
    invoke-static {v2, v7}, Lcom/vlessforu/vpn/ui/SubscriptionScanToggleUi;->showCompact(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V
    :vfu_local_tunnel_no_toggle"""
if "vfu_local_tunnel_no_toggle" not in body:
    if body.count(toggle) != 1:
        raise SystemExit("Subscription-row toggle insertion point changed")
    body = body.replace(toggle, guard, 1)
    src = src[:a] + body + src[b:]
    server_card.write_text(src, encoding="utf-8")

# 3) Find the binary-compatible Compose combinedClickable overload shipped in this APK.
combined = None
for d in dex_dirs:
    for path in d.rglob("*.smali"):
        text = path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if not line.startswith(".method") or "combinedClickable" not in line:
                continue
            if "Landroidx/compose/ui/Modifier;" not in line or ")Landroidx/compose/ui/Modifier;" not in line:
                continue
            if "Lkotlin/jvm/functions/Function0;" not in line:
                continue
            if "Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/interaction/MutableInteractionSource;Landroidx/compose/foundation/Indication;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Ljava/lang/String;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ZLkotlin/jvm/functions/Function0;" in line:
                combined = (path, line, "legacy_full")
                break
            if "Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Ljava/lang/String;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/foundation/interaction/MutableInteractionSource;Lkotlin/jvm/functions/Function0;" in line:
                combined = (path, line, "modern_interaction")
                break
            if "Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/interaction/MutableInteractionSource;Landroidx/compose/foundation/Indication;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Ljava/lang/String;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;" in line:
                combined = (path, line, "legacy")
                break
            if "Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Ljava/lang/String;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ZLkotlin/jvm/functions/Function0;" in line:
                combined = (path, line, "modern")
                break
        if combined:
            break
    if combined:
        break
if not combined:
    candidates = []
    for d in dex_dirs:
        for path in d.rglob("*.smali"):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith(".method") and "combinedClickable" in line:
                    candidates.append(f"{path}: {line}")
    raise SystemExit("No supported combinedClickable overload found:\n" + "\n".join(candidates[:30]))

combined_path, combined_decl, combined_kind = combined
combined_dex = next(d for d in dex_dirs if combined_path.is_relative_to(d))
owner = "L" + combined_path.relative_to(combined_dex).with_suffix("").as_posix() + ";"
method_name = re.search(r"\s([^\s(]+)\(", combined_decl).group(1)
descriptor = combined_decl.split(method_name, 1)[1].split(" ", 1)[0]
if not descriptor.startswith("("):
    raise SystemExit("Could not parse combinedClickable descriptor: " + combined_decl)

# 4) Confirmed deletion of a profile from the LOCAL / "Мои туннели" source.
# The same profile ID is used by the local store and by the displayed card.
helper = root / "smali/com/vlessforu/vpn/ui/ServerCardDelete.smali"
helper.parent.mkdir(parents=True, exist_ok=True)
helper.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDelete;
.super Ljava/lang/Object;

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

long_click = root / "smali/com/vlessforu/vpn/ui/ServerCardLongClick.smali"
long_click.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardLongClick;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final context:Landroid/content/Context;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;

.method public constructor <init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardLongClick;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardLongClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    return-void
.end method

.method public invoke()Ljava/lang/Object;
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardLongClick;->context:Landroid/content/Context;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardLongClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->confirm(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

# 5) Replace card's click-only modifier with combinedClickable. A normal tap
# retains its original action; long-press opens the confirmed local delete action.
card_sig = ".method public static final ServerCard(Lcom/vlessforu/vpn/core/ServerProfile;ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = region(src, card_sig)
click_sig = "Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default"
if "ServerCardLongClickable;->apply" not in body:
    call_pos = body.find(click_sig)
    if call_pos < 0:
        raise SystemExit("ServerCard clickable callsite changed")
    line_start = body.rfind("\n", 0, call_pos) + 1
    line_end = body.find("\n", call_pos)
    invoke_line = body[line_start:line_end]
    expected = "invoke-static/range {v9 .. v14}, Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default(Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Landroidx/compose/foundation/interaction/MutableInteractionSource;Lkotlin/jvm/functions/Function0;ILjava/lang/Object;)Landroidx/compose/ui/Modifier;"
    if invoke_line.strip() != expected:
        raise SystemExit("Unexpected ServerCard click modifier invocation: " + invoke_line.strip())
    prefix = """    sget-object v0, Landroidx/compose/ui/platform/AndroidCompositionLocals_androidKt;->LocalContext:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {v8, v0}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;
    new-instance v6, Lcom/vlessforu/vpn/ui/ServerCardLongClick;
    invoke-direct {v6, v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardLongClick;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;);
    invoke-static {v9, v6, v13}, Lcom/vlessforu/vpn/ui/ServerCardLongClickable;->apply(Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;)Landroidx/compose/ui/Modifier;
    move-result-object v3"""
    next_line_end = body.find("\n", line_end + 1)
    if next_line_end < 0 or "move-result-object v3" not in body[line_end:next_line_end]:
        raise SystemExit("ServerCard clickable result register changed")
    body = body[:line_start] + prefix + body[next_line_end:]
    src = src[:a] + body + src[b:]
    server_card.write_text(src, encoding="utf-8")

# Helper dispatches to the exact Compose overload found in this APK.
apply = root / "smali/com/vlessforu/vpn/ui/ServerCardLongClickable.smali"
if combined_kind == "legacy_full":
    apply_text = f""".class public final Lcom/vlessforu/vpn/ui/ServerCardLongClickable;
.super Ljava/lang/Object;
.method public static apply(Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;)Landroidx/compose/ui/Modifier;
    .locals 11
    move-object v0, p0
    const/4 v1, 0x0
    const/4 v2, 0x0
    const/4 v3, 0x1
    const/4 v4, 0x0
    const/4 v5, 0x0
    const-string v6, "Удалить туннель"
    move-object v7, p1
    const/4 v8, 0x0
    const/4 v9, 0x1
    move-object v10, p2
    invoke-static/range {{v0 .. v10}}, {owner}->{method_name}{descriptor}
    move-result-object v0
    return-object v0
.end method
"""
elif combined_kind == "legacy":
    apply_text = f""".class public final Lcom/vlessforu/vpn/ui/ServerCardLongClickable;
.super Ljava/lang/Object;
.method public static apply(Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;)Landroidx/compose/ui/Modifier;
    .locals 10
    move-object v0, p0
    const/4 v1, 0x0
    const/4 v2, 0x0
    const/4 v3, 0x1
    const/4 v4, 0x0
    const/4 v5, 0x0
    const-string v6, "Удалить туннель"
    move-object v7, p1
    const/4 v8, 0x0
    move-object v9, p2
    invoke-static/range {{v0 .. v9}}, {owner}->{method_name}{descriptor}
    move-result-object v0
    return-object v0
.end method
"""
elif combined_kind == "modern_interaction":
    apply_text = f""".class public final Lcom/vlessforu/vpn/ui/ServerCardLongClickable;
.super Ljava/lang/Object;
.method public static apply(Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;)Landroidx/compose/ui/Modifier;
    .locals 10
    move-object v0, p0
    const/4 v1, 0x1
    const/4 v2, 0x0
    const/4 v3, 0x0
    const-string v4, "Удалить туннель"
    move-object v5, p1
    const/4 v6, 0x0
    const/4 v7, 0x1
    const/4 v8, 0x0
    move-object v9, p2
    invoke-static/range {{v0 .. v9}}, {owner}->{method_name}{descriptor}
    move-result-object v0
    return-object v0
.end method
"""
else:
    apply_text = f""".class public final Lcom/vlessforu/vpn/ui/ServerCardLongClickable;
.super Ljava/lang/Object;
.method public static apply(Landroidx/compose/ui/Modifier;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;)Landroidx/compose/ui/Modifier;
    .locals 9
    move-object v0, p0
    const/4 v1, 0x1
    const/4 v2, 0x0
    const/4 v3, 0x0
    const-string v4, "Удалить туннель"
    move-object v5, p1
    const/4 v6, 0x0
    const/4 v7, 0x1
    move-object v8, p2
    invoke-static/range {{v0 .. v8}}, {owner}->{method_name}{descriptor}
    move-result-object v0
    return-object v0
.end method
"""
apply.write_text(apply_text, encoding="utf-8")

# Static postconditions.
repo_text = repo.read_text(encoding="utf-8")
_, _, aggregate = region(repo_text, ".method public static getAllSubscriptionServers()Ljava/util/List;")
if "local_tunnels_excluded_from_all" not in aggregate:
    raise SystemExit("Local tunnels are not excluded from All Servers")
card_text = server_card.read_text(encoding="utf-8")
_, _, row = region(card_text, ".method public static final SubscriptionRow(")
if "vfu_local_tunnel_no_toggle" not in row:
    raise SystemExit("Local tunnel row still has an on/off switch")
_, _, card = region(card_text, card_sig)
if "ServerCardLongClickable;->apply" not in card:
    raise SystemExit("Server card long-press deletion is not wired")
print("Local tunnels are a separate always-available source; All Servers excludes local profiles; long-press on a local tunnel card opens a confirmed delete action.")
