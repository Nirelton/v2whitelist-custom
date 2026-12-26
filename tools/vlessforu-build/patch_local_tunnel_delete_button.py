#!/usr/bin/env python3
"""Render a direct inline delete control inside WARP server cards."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find(rel):
    hits = [d / rel for d in dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f"Expected one {rel}, found {hits}")
    return hits[0]

def method_region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method " + signature)
    return a, b + len(".end method"), src[a:b + len(".end method")]

# Restore the stock server-card tap. No menu or dialog is inserted on card tap.
card = find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src = card.read_text(encoding="utf-8")
sig = ".method public static final ServerCard(Lcom/vlessforu/vpn/core/ServerProfile;ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = method_region(src, sig)
# Remove the injected wrapper call by instruction lines rather than relying on
# whitespace-sensitive regex matching across smali line endings.
body_lines = body.splitlines(keepends=True)
clean_lines = []
skip_result = False
removed_wrapper = False
for line in body_lines:
    if "ServerCardMenuClick;->wrap" in line:
        removed_wrapper = True
        skip_result = True
        continue
    if skip_result:
        if "move-result-object v13" in line:
            skip_result = False
            continue
        skip_result = False
    clean_lines.append(line)
if not removed_wrapper:
    raise SystemExit("Could not locate injected server-card tap wrapper")
body = "".join(clean_lines)
if "ServerCardMenuClick;->wrap" in body:
    raise SystemExit("Could not restore stock server-card tap callback")

# Wrap only the card's existing content lambda. It remains the original card;
# a compact delete action is appended to its trailing edge in the same card.
if "ServerCardContentWithDelete" not in body:
    anchor = "    move-result-object v7\n"
    pos = body.find(anchor)
    card_call = "    invoke-static/range {v3 .. v9}, Landroidx/compose/material3/CardKt;->ElevatedCard("
    card_pos = body.find(card_call)
    if pos < 0 or card_pos < pos:
        raise SystemExit("Could not locate ElevatedCard content lambda")
    wrap = """    new-instance v10, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;
    invoke-direct {v10, v1, v7}, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;-><init>(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/internal/ComposableLambdaImpl;)V
    new-instance v11, Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    const v12, -0x5a31d2c7
    const/4 v13, 0x0
    invoke-direct {v11, v12, v10, v13}, Landroidx/compose/runtime/internal/ComposableLambdaImpl;-><init>(ILjava/lang/Object;Z)V
    move-object v7, v11
"""
    body = body[:pos + len(anchor)] + wrap + body[pos + len(anchor):]
    src = src[:a] + body + src[b:]
    card.write_text(src, encoding="utf-8")

# Wrapper for the real Card ColumnScope content. The first Function3 argument
# is ColumnScope; Composer is the SECOND argument (p2), never p1.
wrapper = root / "smali/com/vlessforu/vpn/ui/ServerCardContentWithDelete.smali"
wrapper.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function3;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;
.field private final original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;

.method public constructor <init>(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/internal/ComposableLambdaImpl;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;->original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    return-void
.end method

.method public invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    .locals 9
    # ElevatedCard gives ColumnScope, Composer, changed. Replace its content
    # with a Row: the original card content occupies weighted space and the
    # WARP-only delete action sits beside it, in the same horizontal line.
    check-cast p2, Landroidx/compose/runtime/GapComposer;
    new-instance v0, Lcom/vlessforu/vpn/ui/ServerCardRowContent;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    iget-object v2, p0, Lcom/vlessforu/vpn/ui/ServerCardContentWithDelete;->original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    invoke-direct {v0, v1, v2}, Lcom/vlessforu/vpn/ui/ServerCardRowContent;-><init>(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/internal/ComposableLambdaImpl;)V
    new-instance v1, Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    const v2, -0x5a31d2c7
    const/4 v3, 0x0
    invoke-direct {v1, v2, v0, v3}, Landroidx/compose/runtime/internal/ComposableLambdaImpl;-><init>(ILjava/lang/Object;Z)V

    sget-object v2, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    sget-object v3, Landroidx/compose/foundation/layout/OffsetKt;->Start:Landroidx/compose/foundation/layout/Arrangement$End$1;
    sget-object v4, Landroidx/compose/ui/Alignment$Companion;->CenterVertically:Landroidx/compose/ui/BiasAlignment$Vertical;
    move-object v5, v1
    move-object v6, p2
    const/16 v7, 0x36
    const/4 v8, 0x0
    invoke-static/range {v2 .. v8}, Landroidx/compose/foundation/layout/RowKt;->Row(Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/layout/Arrangement$Horizontal;Landroidx/compose/ui/Alignment$Vertical;Lkotlin/jvm/functions/Function3;Landroidx/compose/runtime/GapComposer;II)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

row_content = root / "smali/com/vlessforu/vpn/ui/ServerCardRowContent.smali"
row_content.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardRowContent;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function3;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;
.field private final original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;

.method public constructor <init>(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/internal/ComposableLambdaImpl;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardRowContent;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardRowContent;->original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    return-void
.end method

.method public invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    .locals 8
    # RowScope is p1; the active Composer is p2.
    check-cast p1, Landroidx/compose/foundation/layout/RowScope;
    check-cast p2, Landroidx/compose/runtime/GapComposer;

    # Place the original Column content in the weighted left side of the row.
    sget-object v0, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    const/high16 v1, 0x3f800000
    const/4 v2, 0x1
    invoke-interface {p1, v0, v1, v2}, Landroidx/compose/foundation/layout/RowScope;->weight(Landroidx/compose/ui/Modifier;FZ)Landroidx/compose/ui/Modifier;
    move-result-object v0
    sget-object v1, Landroidx/compose/foundation/layout/OffsetKt;->Top:Landroidx/compose/foundation/layout/Arrangement$Top$1;
    sget-object v2, Landroidx/compose/ui/Alignment$Companion;->Start:Landroidx/compose/ui/BiasAlignment$Horizontal;
    iget-object v3, p0, Lcom/vlessforu/vpn/ui/ServerCardRowContent;->original:Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    move-object v4, p2
    const/16 v5, 0x36
    const/4 v6, 0x0
    invoke-static/range {v0 .. v6}, Landroidx/compose/foundation/layout/ColumnKt;->Column(Landroidx/compose/ui/Modifier;Landroidx/compose/foundation/layout/Arrangement$Vertical;Landroidx/compose/ui/Alignment$Horizontal;Lkotlin/jvm/functions/Function3;Landroidx/compose/runtime/GapComposer;II)V

    # The helper itself checks WARP mode and profile type. Ordinary server
    # cards still render only their original content.
    sget-object v0, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardRowContent;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v1, p2, v0}, Lcom/vlessforu/vpn/ui/ServerCardDeleteButton;->Show(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

# Compact action appears only in WARP mode and only for profiles in the
# dedicated WARP store. It is aligned to the trailing edge of the server card.
button = root / "smali/com/vlessforu/vpn/ui/ServerCardDeleteButton.smali"
button.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDeleteButton;
.super Ljava/lang/Object;

.method public static Show(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V
    .locals 12
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :delete_button_done
    invoke-static {p0}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v0
    if-eqz v0, :delete_button_done

    sget-object v0, Landroidx/compose/ui/platform/AndroidCompositionLocals_androidKt;->LocalContext:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;

    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;
    invoke-direct {v1, v0, p0}, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V

    const/4 v3, 0x1
    const/4 v4, 0x0
    const/4 v5, 0x0
    const/4 v6, 0x0
    new-instance v7, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonContent;
    invoke-direct {v7}, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonContent;-><init>()V
    new-instance v8, Landroidx/compose/runtime/internal/ComposableLambdaImpl;
    const v9, -0x5a31d2c7
    const/4 v10, 0x0
    invoke-direct {v8, v9, v7, v10}, Landroidx/compose/runtime/internal/ComposableLambdaImpl;-><init>(ILjava/lang/Object;Z)V

    const/high16 v9, 0x30000000
    move-object v2, p2
    move-object v7, v8
    move-object v8, p1
    invoke-static/range {v1 .. v9}, Landroidx/compose/material3/CardKt;->TextButton(Lkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;ZLandroidx/compose/ui/graphics/Shape;Landroidx/compose/material3/ButtonColors;Landroidx/compose/foundation/layout/PaddingValues;Lkotlin/jvm/functions/Function3;Landroidx/compose/runtime/GapComposer;I)V

    :delete_button_done
    return-void
.end method
""", encoding="utf-8")

content_class = root / "smali/com/vlessforu/vpn/ui/ServerCardDeleteButtonContent.smali"
content_class.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonContent;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function3;

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    .locals 24
    # TextButton content signature is (RowScope, Composer, changed).
    check-cast p2, Landroidx/compose/runtime/GapComposer;
    const-string v2, "×"
    sget-object v3, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
    const-wide/16 v4, 0x0
    const-wide/16 v6, 0x0
    const/4 v8, 0x0
    const/4 v9, 0x0
    const-wide/16 v10, 0x0
    const/4 v12, 0x0
    const-wide/16 v13, 0x0
    const/4 v15, 0x0
    const/4 v0, 0x0
    move/16 v16, v0
    move/16 v17, v0
    move/16 v18, v0
    move/16 v19, v0
    move-object/16 v20, p2
    const/high16 v0, 0x180000
    move/16 v21, v0
    const/4 v0, 0x0
    move/16 v22, v0
    const v0, 0x1ffbe
    move/16 v23, v0
    invoke-static/range {v2 .. v23}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk(Ljava/lang/String;Landroidx/compose/ui/Modifier;JJLandroidx/compose/ui/text/font/FontWeight;Landroidx/compose/ui/text/font/SystemFontFamily;JLandroidx/compose/ui/text/style/TextAlign;JIZIILandroidx/compose/ui/text/TextStyle;Landroidx/compose/runtime/GapComposer;III)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")


# Remove the legacy dialog route entirely. The WARP card has one direct
# inline delete action; tapping the card itself remains the stock connect action.
helper = find("com/vlessforu/vpn/ui/ServerCardDelete.smali")
helper_text = helper.read_text(encoding="utf-8")
for legacy_method in ("showMenu", "confirm"):
    pattern = r"(?ms)^\.method public static " + legacy_method + r"\([^\n]*\)V\n.*?^\.end method\n?"
    helper_text, removed = re.subn(pattern, "", helper_text)
    if removed != 1:
        raise SystemExit(f"Expected to remove exactly one legacy {legacy_method} dialog method, removed={removed}")
helper.write_text(helper_text, encoding="utf-8")

# WARP list entries are copied with a synthetic pool ID. Membership must be
# checked by WarpProfile.key, never by the copied ServerProfile.id.
warp_predicate = r""".method public static isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    .locals 7
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
    move-result v0
    if-eqz v0, :delete_check_local_source
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v0
    return v0
    :delete_check_local_source
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localSubscription()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;)Ljava/util/List;
    move-result-object v1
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
.end method"""
helper_a=helper_text.find(".method public static isDeletable(")
helper_b=helper_text.find(".end method",helper_a)
if helper_a<0 or helper_b<0: raise SystemExit("isDeletable method missing")
helper_text=helper_text[:helper_a]+warp_predicate+helper_text[helper_b+len(".end method"):]
# Preserve local-tunnel ID deletion, but use stable WARP config keys for WARP profiles.
import textwrap
target_pattern = re.compile(
    r'(?m)^([ \t]*)invoke-virtual \{p1\}, Lcom/vlessforu/vpn/core/ServerProfile;->getId\(\)Ljava/lang/String;\n'
    r'\1move-result-object v4\n\1const/4 v5, 0x0$'
)
target_replacement = textwrap.dedent("""\
    if-eqz v9, :delete_local_target_original_id
    invoke-static {p1}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v4
    goto :delete_local_target_key_ready
    :delete_local_target_original_id
    invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v4
    :delete_local_target_key_ready
    const/4 v5, 0x0""")
helper_text, target_count = target_pattern.subn(lambda m: textwrap.indent(target_replacement, m.group(1)), helper_text, count=1)
if target_count != 1: raise SystemExit(f"delete target ID anchor mismatch: {target_count}")

candidate_pattern = re.compile(
    r'(?m)^([ \t]*)invoke-virtual \{v6\}, Lcom/vlessforu/vpn/core/ServerProfile;->getId\(\)Ljava/lang/String;\n'
    r'\1move-result-object v7\n\1invoke-virtual \{v4, v7\}, Ljava/lang/String;->equals\(Ljava/lang/Object;\)Z$'
)
candidate_replacement = textwrap.dedent("""\
    if-eqz v9, :delete_local_candidate_original_id
    invoke-static {v6}, Lcom/vlessforu/vpn/data/WarpProfile;->key(Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v7
    goto :delete_local_candidate_key_ready
    :delete_local_candidate_original_id
    invoke-virtual {v6}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v7
    :delete_local_candidate_key_ready
    invoke-virtual {v4, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z""")
helper_text, candidate_count = candidate_pattern.subn(lambda m: textwrap.indent(candidate_replacement, m.group(1)), helper_text, count=1)
if candidate_count != 1: raise SystemExit(f"delete candidate ID anchor mismatch: {candidate_count}")
helper.write_text(helper_text, encoding="utf-8")



for legacy_class in (
    "ServerCardMenuClick.smali",
    "ServerCardMenuOpen.smali",
    "ServerCardMenuDelete.smali",
    "ServerCardDeleteConfirm.smali",
):
    for dex_dir in dirs:
        candidate = dex_dir / "com/vlessforu/vpn/ui" / legacy_class
        if candidate.exists():
            candidate.unlink()


click = root / "smali/com/vlessforu/vpn/ui/ServerCardDeleteButtonClick.smali"
click.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final context:Landroid/content/Context;
.field private final profile:Lcom/vlessforu/vpn/core/ServerProfile;

.method public constructor <init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;->context:Landroid/content/Context;
    iput-object p2, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    return-void
.end method

.method public invoke()Ljava/lang/Object;
    .locals 2
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;->context:Landroid/content/Context;
    iget-object v1, p0, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;->profile:Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->deleteLocal(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

# Static guards: no dialog/menu tap wrapper, no old detached button invocation,
# and the composer is always read from Function3 argument p2.
card_text = card.read_text(encoding="utf-8")
_, _, card_body = method_region(card_text, sig)
assert "ServerCardMenuClick;->wrap" not in card_body
assert "ServerCardContentWithDelete" in card_body
assert "ServerCardRowContent" in wrapper.read_text(encoding="utf-8")
assert "WarpProfile;->key" in helper_text
assert "ServerCardDeleteButton;->Show" in row_content.read_text(encoding="utf-8")
assert chr(36) * 2 + "INSTANCE" in wrapper.read_text(encoding="utf-8")
content_text = content_class.read_text(encoding="utf-8")
assert "check-cast p2, Landroidx/compose/runtime/GapComposer;" in content_text
assert "check-cast p1, Landroidx/compose/runtime/GapComposer;" not in content_text
assert "Text-Nvy7gAk" in content_text
assert "WarpMode;->isEnabled()Z" in button.read_text(encoding="utf-8")
assert "showMenu" not in helper.read_text(encoding="utf-8")
assert "confirm" not in helper.read_text(encoding="utf-8")
for legacy_class in ("ServerCardMenuClick.smali", "ServerCardMenuOpen.smali", "ServerCardMenuDelete.smali", "ServerCardDeleteConfirm.smali"):
    assert not any((d / "com/vlessforu/vpn/ui" / legacy_class).exists() for d in dirs)
print("Inline WARP delete control installed; legacy WARP action/confirmation dialogs removed; stock card tap retained; Function3 Composer argument p2 validated.")
