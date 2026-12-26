#!/usr/bin/env python3
"""Reuse the stock server-row delete button for WARP profiles and harden ping sorting."""
from pathlib import Path
import re
import sys
import textwrap

root = Path(sys.argv[1])
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find(rel):
    hits = [d / rel for d in dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f"Expected one {rel}, found {hits}")
    return hits[0]

def region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + signature)
    return a, b + len(".end method"), src[a:b + len(".end method")]

# 1) Restore the stock server-card click/content path. The server picker uses
# its own LazyColumn row; injecting into ServerCard never reached that list.
card = find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src = card.read_text(encoding="utf-8")
card_sig = ".method public static final ServerCard(Lcom/vlessforu/vpn/core/ServerProfile;ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = region(src, card_sig)

lines = body.splitlines(keepends=True)
clean = []
skip_result = False
for line in lines:
    if "ServerCardMenuClick;->wrap" in line:
        skip_result = True
        continue
    if skip_result:
        if "move-result-object" in line:
            skip_result = False
            continue
        skip_result = False
    clean.append(line)
body = "".join(clean)

# Remove the previous incorrect content wrapper if it exists.
wrapper_start = body.find("    new-instance v10, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;")
if wrapper_start >= 0:
    wrapper_end_anchor = "    move-object v7, v11\n"
    wrapper_end = body.find(wrapper_end_anchor, wrapper_start)
    if wrapper_end < 0:
        raise SystemExit("Could not remove previous ServerCard content wrapper")
    body = body[:wrapper_start] + body[wrapper_end + len(wrapper_end_anchor):]

if "ServerCardMenuClick;->wrap" in body or "ServerCardContentWithDelete" in body:
    raise SystemExit("ServerCard is not restored to stock behavior")
src = src[:a] + body + src[b:]
card.write_text(src, encoding="utf-8")

# 2) Keep the existing WARP-aware storage deletion helper, but remove every
# dialog/menu route. The stock list row owns the visible TextButton.
helper = find("com/vlessforu/vpn/ui/ServerCardDelete.smali")
helper_text = helper.read_text(encoding="utf-8")

for legacy_method in ("showMenu", "confirm"):
    pattern = r"(?ms)^\.method public static " + legacy_method + r"\([^\n]*\)V\n.*?^\.end method\n?"
    helper_text, removed = re.subn(pattern, "", helper_text)
    if removed > 1:
        raise SystemExit(f"Unexpected duplicate {legacy_method} methods: {removed}")

warp_predicate = r""".method public static isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    .locals 7
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :warp_delete_check_local
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v1
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->loadSeparate()Ljava/util/List;
    move-result-object v2
    if-eqz v2, :warp_delete_not
    invoke-interface {v2}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v3
    :warp_delete_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4
    if-eqz v4, :warp_delete_not
    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v4}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v1, v5}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :warp_delete_loop
    const/4 v0, 0x1
    return v0

    :warp_delete_check_local
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v1
    invoke-static {v1}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v2
    if-eqz v2, :warp_delete_not
    invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v1
    invoke-interface {v2}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v3
    :warp_delete_local_loop
    invoke-interface {v3}, Ljava/util/Iterator;->hasNext()Z
    move-result v4
    if-eqz v4, :warp_delete_not
    invoke-interface {v3}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v4
    check-cast v4, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-virtual {v4}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v5
    invoke-virtual {v1, v5}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v6
    if-eqz v6, :warp_delete_local_loop
    const/4 v0, 0x1
    return v0

    :warp_delete_not
    const/4 v0, 0x0
    return v0
.end method"""
ha = helper_text.find(".method public static isDeletable(")
hb = helper_text.find(".end method", ha)
if ha < 0 or hb < 0:
    raise SystemExit("ServerCardDelete.isDeletable missing")
helper_text = helper_text[:ha] + warp_predicate + helper_text[hb + len(".end method"):]

# The WARP store uses a stable profile key because server-list copies can have
# a synthetic ID. Remove by WarpProfile.key, not ServerProfile.id.
delete_sig = ".method public static deleteLocal(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V"
da, db, delete_body = region(helper_text, delete_sig)
if "WarpProfile;->key" not in delete_body:
    delete_body = delete_body.replace(
        "    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;\n"
        "    move-result-object v4\n"
        "    const/4 v5, 0x0",
        "    if-eqz v9, :delete_local_target_original_id\n"
        "    invoke-static {p1}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;\n"
        "    move-result-object v4\n"
        "    goto :delete_local_target_key_ready\n"
        "    :delete_local_target_original_id\n"
        "    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;\n"
        "    move-result-object v4\n"
        "    :delete_local_target_key_ready\n"
        "    const/4 v5, 0x0",
        1,
    )
    delete_body = delete_body.replace(
        "    invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;\n"
        "    move-result-object v7\n"
        "    invoke-virtual {v4, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z",
        "    if-eqz v9, :delete_local_candidate_original_id\n"
        "    invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;\n"
        "    move-result-object v7\n"
        "    goto :delete_local_candidate_key_ready\n"
        "    :delete_local_candidate_original_id\n"
        "    invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;\n"
        "    move-result-object v7\n"
        "    :delete_local_candidate_key_ready\n"
        "    invoke-virtual {v4, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z",
        1,
    )
    if "WarpProfile;->key" not in delete_body:
        raise SystemExit("Could not patch WARP stable-key deletion")
    helper_text = helper_text[:da] + delete_body + helper_text[db:]
helper.write_text(helper_text, encoding="utf-8")

# 3) Find the actual stock LazyColumn server-row lambda. Its original TextButton
# is conditional on $onDeleteServer; supply a WARP-aware callback only for
# profiles that belong to the separate WARP store.
row_candidates = []
for d in dirs:
    for p in d.rglob("*ServerListBottomSheetKt*items*default*4.smali"):
        text = p.read_text(encoding="utf-8", errors="replace")
        if "$onDeleteServer$inlined" in text and "ServerProfile" in text:
            row_candidates.append((p, text))
if len(row_candidates) != 1:
    raise SystemExit(f"Expected one stock server-row lambda, found {[str(x[0]) for x in row_candidates]}")
row, row_src = row_candidates[0]
row_sig = ".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
ra, rb, row_body = region(row_src, row_sig)

if "WarpDeleteServerCallback" not in row_body:
    callback_load = "    iget-object v1, v1, Lcom/vlessforu/vpn/ui/components/ServerListBottomSheetKt$ServerListBottomSheet$lambda$6$0$2$0$$inlined$items$default$4;->$onDeleteServer$inlined:Lkotlin/jvm/functions/Function1;\n"
    if callback_load not in row_body:
        raise SystemExit("Stock onDeleteServer callback load changed")
    callback_setup = callback_load + """    move-object/from16 v14, p1
    invoke-static {v14}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v14
    if-eqz v14, :cond_12
    sget-object v15, Landroidx/compose/ui/platform/AndroidCompositionLocals_androidKt;->LocalContext:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {v13, v15}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v15
    check-cast v15, Landroid/content/Context;
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v14
    new-instance v2, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;
    invoke-direct {v2, v15, v1, v14}, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;-><init>(Landroid/content/Context;Lkotlin/jvm/functions/Function1;Z)V
    move-object v1, v2
"""
    row_body = row_body.replace(callback_load, callback_setup, 1)
    row_src = row_src[:ra] + row_body + row_src[rb:]
    row.write_text(row_src, encoding="utf-8")

# Function1 consumed by the stock TextButton's existing click wrapper.
warp_delete_callback = root / "smali/com/vlessforu/vpn/ui/WarpDeleteServerCallback.smali"
warp_delete_callback.parent.mkdir(parents=True, exist_ok=True)
warp_delete_callback.write_text(r""".class public final Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;

.field private final context:Landroid/content/Context;
.field private final original:Lkotlin/jvm/functions/Function1;
.field private final warpMode:Z

.method public constructor <init>(Landroid/content/Context;Lkotlin/jvm/functions/Function1;Z)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->original:Lkotlin/jvm/functions/Function1;
    iput-boolean p3, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->warpMode:Z
    return-void
.end method

.method public invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 2
    check-cast p1, Lcom/vlessforu/vpn/core/ServerProfile;
    iget-boolean v0, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->warpMode:Z
    if-eqz v0, :warp_delete_original
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->context:Landroid/content/Context;
    invoke-static {v0, p1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->deleteLocal(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    goto :warp_delete_done
    :warp_delete_original
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/WarpDeleteServerCallback;->original:Lkotlin/jvm/functions/Function1;
    if-eqz v0, :warp_delete_done
    invoke-interface {v0, p1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    :warp_delete_done
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

# 4) The original PING_ORDER synthetic comparator is shared with unrelated
# parser lambdas. In WARP mode, use a small type-safe ServerProfile comparator.
mode = find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
mode_src = mode.read_text(encoding="utf-8")
mode_sig = ".method public static final ServerListBottomSheet(Landroidx/compose/material3/SheetState;Ljava/util/List;Ljava/lang/String;ZLkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function1;ZLkotlin/jvm/functions/Function1;Lcom/vlessforu/vpn/core/ServerPriority;Lkotlin/jvm/functions/Function1;Landroidx/compose/runtime/GapComposer;I)V"
ma, mb, mode_body = region(mode_src, mode_sig)
stock_order = "    sget-object v0, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->PING_ORDER:Lcom/vlessforu/vpn/parser/ShareLinks$amnezia$$inlined$sortedBy$1;\n"
if "WarpPingComparator" not in mode_body:
    if stock_order not in mode_body:
        raise SystemExit("PING_ORDER sort callsite missing from ServerListBottomSheet")
    replacement = """    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :vfu_stock_ping_order
    new-instance v0, Lcom/vlessforu/vpn/ui/WarpPingComparator;
    invoke-direct {v0}, Lcom/vlessforu/vpn/ui/WarpPingComparator;-><init>()V
    goto :vfu_ping_order_ready
    :vfu_stock_ping_order
    sget-object v0, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->PING_ORDER:Lcom/vlessforu/vpn/parser/ShareLinks$amnezia$$inlined$sortedBy$1;
    :vfu_ping_order_ready
"""
    mode_body = mode_body.replace(stock_order, replacement, 1)
    mode_src = mode_src[:ma] + mode_body + mode_src[mb:]
    mode.write_text(mode_src, encoding="utf-8")

ping_comparator = root / "smali/com/vlessforu/vpn/ui/WarpPingComparator.smali"
ping_comparator.write_text(r""".class public final Lcom/vlessforu/vpn/ui/WarpPingComparator;
.super Ljava/lang/Object;
.implements Ljava/util/Comparator;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public compare(Ljava/lang/Object;Ljava/lang/Object;)I
    .locals 7
    if-ne p1, p2, :compare_distinct
    const/4 v0, 0x0
    return v0

    :compare_distinct
    if-eqz p1, :compare_left_null
    if-eqz p2, :compare_right_null

    check-cast p1, Lcom/vlessforu/vpn/core/ServerProfile;
    check-cast p2, Lcom/vlessforu/vpn/core/ServerProfile;

    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getPing()J
    move-result-wide v0
    invoke-virtual {p2}, Lcom/vlessforu/vpn/core/ServerProfile;->getPing()J
    move-result-wide v2
    const-wide/16 v4, 0x0

    cmp-long v6, v0, v4
    if-ltz v6, :compare_first_unknown
    cmp-long v6, v2, v4
    if-ltz v6, :compare_second_unknown
    cmp-long v6, v0, v2
    if-eqz v6, :compare_tie
    return v6

    :compare_first_unknown
    cmp-long v6, v2, v4
    if-ltz v6, :compare_tie
    const/4 v6, 0x1
    return v6

    :compare_second_unknown
    const/4 v6, -0x1
    return v6

    :compare_tie
    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v0
    invoke-virtual {p2}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v1
    invoke-virtual {v0, v1}, Ljava/lang/String;->compareTo(Ljava/lang/String;)I
    move-result v0
    return v0

    :compare_left_null
    if-eqz p2, :compare_both_null
    const/4 v0, 0x1
    return v0

    :compare_right_null
    const/4 v0, -0x1
    return v0

    :compare_both_null
    const/4 v0, 0x0
    return v0
.end method
""", encoding="utf-8")

# Remove the obsolete card-only UI and all menu/dialog artifacts.
for rel in (
    "com/vlessforu/vpn/ui/ServerCardContentWithDelete.smali",
    "com/vlessforu/vpn/ui/ServerCardDeleteButton.smali",
    "com/vlessforu/vpn/ui/ServerCardDeleteButtonClick.smali",
    "com/vlessforu/vpn/ui/ServerCardDeleteButtonContent.smali",
    "com/vlessforu/vpn/ui/ServerCardMenuClick.smali",
    "com/vlessforu/vpn/ui/ServerCardMenuOpen.smali",
    "com/vlessforu/vpn/ui/ServerCardMenuDelete.smali",
    "com/vlessforu/vpn/ui/ServerCardDeleteConfirm.smali",
):
    for d in dirs:
        candidate = d / rel
        if candidate.exists():
            candidate.unlink()

# Static assertions: stock TextButton is retained in the real server-row
# lambda, WARP profiles receive a deletion callback, and WARP ping sorting
# bypasses the shared synthetic comparator.
row_check = row.read_text(encoding="utf-8")
_, _, row_check_body = region(row_check, row_sig)
assert "WarpDeleteServerCallback" in row_check_body
assert "CardKt;->TextButton(" in row_check_body
assert "ServerCardDelete;->isDeletable" in row_check_body
assert "ServerCardDeleteButton;->Show" not in row_check_body
mode_check = mode.read_text(encoding="utf-8")
_, _, mode_check_body = region(mode_check, mode_sig)
assert "WarpPingComparator" in mode_check_body
assert "CollectionsKt;->sortedWith" in mode_check_body
assert "ServerCardContentWithDelete" not in card.read_text(encoding="utf-8")
assert "ServerCardMenuClick;->wrap" not in card.read_text(encoding="utf-8")
assert "WarpProfile;->key" in helper.read_text(encoding="utf-8")
assert "showMenu" not in helper.read_text(encoding="utf-8")
assert "confirm" not in helper.read_text(encoding="utf-8")
print("Stock server-row TextButton wired to WARP stable-key deletion; WARP ping sort uses null/unknown-safe ServerProfile comparator.")
