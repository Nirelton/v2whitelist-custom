#!/usr/bin/env python3
"""Replace the local-tunnel tap menu with an inline Compose Delete button."""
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

# Restore the original card tap callback. The previous patch replaced it with
# a dialog menu; taps must once again open the server list as in stock VFU.
card = find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src = card.read_text(encoding="utf-8")
sig = ".method public static final ServerCard(Lcom/vlessforu/vpn/core/ServerProfile;ZLkotlin/jvm/functions/Function0;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V"
a, b, body = method_region(src, sig)
body = re.sub(
    r"\n\s*invoke-static \{v8, v1, v13\}, Lcom/vlessforu/vpn/ui/ServerCardMenuClick;->wrap\(Landroidx/compose/runtime/GapComposer;Lcom/vlessforu/vpn/core/ServerProfile;Lkotlin/jvm/functions/Function0;\)Lkotlin/jvm/functions/Function0;\n\s*move-result-object v13",
    "",
    body,
)
if "ServerCardMenuClick;->wrap" in body:
    raise SystemExit("Could not restore stock ServerCard click callback")

# Add the inline button immediately after the card, in the same LazyColumn item.
if "ServerCardDeleteButton;->Show" not in body:
    needle = "    invoke-static/range {v3 .. v9}, Landroidx/compose/material3/CardKt;->ElevatedCard("
    pos = body.find(needle)
    if pos < 0:
        raise SystemExit("ServerCard ElevatedCard call changed")
    line_end = body.find("\n", pos)
    if line_end < 0:
        raise SystemExit("ServerCard ElevatedCard call line missing")
    insert = (
        "\n    # vfu_inline_warp_delete_button\n"
        "    invoke-static {v1, v8}, Lcom/vlessforu/vpn/ui/ServerCardDeleteButton;->Show(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/GapComposer;)V"
    )
    body = body[:line_end] + insert + body[line_end:]
    src = src[:a] + body + src[b:]
    card.write_text(src, encoding="utf-8")

# A normal Material3 TextButton is rendered under each local/WARP card.
# It is only emitted when the exact profile exists in the active local store.
button = root / "smali/com/vlessforu/vpn/ui/ServerCardDeleteButton.smali"
button.write_text(r""".class public final Lcom/vlessforu/vpn/ui/ServerCardDeleteButton;
.super Ljava/lang/Object;

.method public static Show(Lcom/vlessforu/vpn/core/ServerProfile;Landroidx/compose/runtime/GapComposer;)V
    .locals 12
    invoke-static {p0}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->isDeletable(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v0
    if-eqz v0, :delete_button_done

    sget-object v0, Landroidx/compose/ui/platform/AndroidCompositionLocals_androidKt;->LocalContext:Landroidx/compose/runtime/StaticProvidableCompositionLocal;
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->consume(Landroidx/compose/runtime/ProvidableCompositionLocal;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/content/Context;

    new-instance v1, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;
    invoke-direct {v1, v0, p0}, Lcom/vlessforu/vpn/ui/ServerCardDeleteButtonClick;-><init>(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V

    sget-object v2, Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;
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
    # Composable Function3 arguments are (Composer, changed, changed2): p1 is Composer.\n    check-cast p1, Landroidx/compose/runtime/GapComposer;
    const-string v2, "Удалить"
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
    move-object/16 v20, p1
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
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/ui/ServerCardDelete;->confirm(Landroid/content/Context;Lcom/vlessforu/vpn/core/ServerProfile;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""", encoding="utf-8")

content_source = content_class.read_text(encoding="utf-8")
if "check-cast p1, Landroidx/compose/runtime/GapComposer;" not in content_source:
    raise SystemExit("Composable lambda must read Composer from Function3 argument p1")
if "check-cast p2, Landroidx/compose/runtime/GapComposer;" in content_source:
    raise SystemExit("Invalid Function3 argument cast survived")
print("Inline WARP delete button patch applied; Compose Function3 composer argument validated")
