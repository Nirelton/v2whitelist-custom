#!/usr/bin/env python3
"""Stage 13: scan only the explicit enabled-source pool; source-local UI/counts; passive rows."""
from pathlib import Path
import sys
import re

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

def find(rel):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)!=1:
        raise SystemExit(f"Expected exactly one {rel}; found {hits}")
    return hits[0]

def replace_sequence(body, instructions, replacement):
    # Smali inserts .line directives between bytecode instructions.
    parts=[re.escape(x.strip()) for x in instructions]
    sep=r"\s*(?:\.line\s+\d+\s*)*"
    pattern=sep.join(parts)
    updated,n=re.subn(pattern,replacement,body,count=1)
    if n!=1:
        raise SystemExit(f"Expected one instruction sequence, found {n}: {instructions[0]}")
    return updated

def region(src,sig):
    a=src.find(sig)
    b=src.find(".end method",a)
    if a<0 or b<0:
        raise SystemExit(f"Missing method {sig}")
    return a,b,src[a:b]

# A. Restore the exact VFU 3.1.1 scan entry semantics: rebuild the aggregate
# source pool synchronously, then read getUsable(). This preserves the repository
# flow consumed by the scanner instead of bypassing it with a second source read.
main_path=find("com/vlessforu/vpn/ui/MainViewModel.smali")
main=main_path.read_text(encoding="utf-8")
scan_sig=".method public final testPingAll(Ljava/util/List;)V"
a,b,body=region(main,scan_sig)
direct="""    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object p1"""
stable="""    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getUsable()Ljava/util/List;
    move-result-object p1"""
if direct in body:
    body=body.replace(direct,stable,1)
elif stable not in body:
    raise SystemExit("testPingAll scan input anchor missing")
if "rebuildScanPool()V" not in body:
    body=body.replace(scan_sig+"\n    .locals 3",scan_sig+"\n    .locals 3\n    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V",1)
main=main[:a]+body+main[b:]
main_path.write_text(main,encoding="utf-8")

# B. Restore robust source resolution through getAllSourceSubscriptions. Unlike
# SubscriptionStore.get(id), this includes both published and custom sources.
# It also includes builtin exactly once. Never use activeId/_servers fallback.
repo_path=find("com/vlessforu/vpn/data/ServerRepository.smali")
repo=repo_path.read_text(encoding="utf-8")
servers_sig=".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
a,b,_=region(repo,servers_sig)
replacement=r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
    .locals 6
    const-string v0, "local"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :servers_find_source
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->localServers()Ljava/util/List;
    move-result-object v0
    return-object v0

    :servers_find_source
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;
    move-result-object v0
    invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v1
    :servers_source_loop
    invoke-interface {v1}, Ljava/util/Iterator;->hasNext()Z
    move-result v2
    if-eqz v2, :servers_source_missing
    invoke-interface {v1}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v2
    check-cast v2, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v3, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v3
    if-eqz v3, :servers_source_loop
    sget-object v4, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    invoke-static {v2, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->loadServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    invoke-static {v2, v0}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->sanitizeSourceServers(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)Ljava/util/List;
    move-result-object v0
    return-object v0

    :servers_source_missing
    sget-object v0, Lkotlin/collections/EmptyList;->INSTANCE:Lkotlin/collections/EmptyList;
    return-object v0
.end method"""
repo=repo[:a]+replacement+repo[b+len(".end method"):]
repo_path.write_text(repo,encoding="utf-8")

# C. Subscription row: remove its click handler entirely. The trailing switch
# remains interactive and is the only control that changes scan inclusion.
ui_path=find("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
ui=ui_path.read_text(encoding="utf-8")
row_anchor="invoke-static/range {v2 .. v10}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->SubscriptionRow("
row_call=ui.find(row_anchor)
if row_call<0:
    raise SystemExit("SubscriptionRow callsite not found in subscription sheet lambda")
ua=ui.rfind(".method ",0,row_call)
ub=ui.find(".end method",row_call)
if ua<0 or ub<0:
    raise SystemExit("SubscriptionRow containing method boundaries not found")
ubody=ui[ua:ub]
click_instructions=[
"invoke-static/range {v7 .. v12}, Landroidx/compose/foundation/ImageKt;->clickable-oSLSa3U$default(Landroidx/compose/ui/Modifier;ZLjava/lang/String;Landroidx/compose/ui/semantics/Role;Lkotlin/jvm/functions/Function0;I)Landroidx/compose/ui/Modifier;",
"move-result-object v2"
]
passive="""    # Subscription cards are display-only; the scan switch remains the control.
    move-object v2, v7"""
if "clickable-oSLSa3U$default" in ubody:
    ubody=replace_sequence(ubody,click_instructions,passive)
elif "Subscription cards are display-only" not in ubody:
    raise SystemExit("Subscription row click call not found")

# Preserve the first ID comparison and its Boolean result in v3. It feeds
# a later Compose branch; replacing it caused the String/Boolean VerifyError.
# Replace only the count-selection tail.
count_instructions=[
"invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;",
"move-result-object v5",
"invoke-static {v5, v4}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z",
"move-result v4",
"if-eqz v4, :cond_2",
"iget v4, v11, Lcom/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0;->f$9:I",
"goto :goto_3",
":cond_2",
"invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getServerCount()I",
"move-result v4",
":goto_3"
]
count_new="""    # v3 is a live Boolean in the surrounding Compose branch. Keep the
    # temporary source ID/list in the otherwise-unused v39 to preserve its type.
    invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v39
    invoke-static/range {v39 .. v39}, Lcom/vlessforu/vpn/data/ServerRepository;->serversOf(Ljava/lang/String;)Ljava/util/List;
    move-result-object v39
    invoke-interface/range {v39 .. v39}, Ljava/util/List;->size()I
    move-result v4"""
if "ServerRepository;->serversOf(Ljava/lang/String;)Ljava/util/List;" not in ubody:
    ubody=replace_sequence(ubody,count_instructions,count_new)

# D. Redirect the existing full-row click to the same scan-inclusion state as
# the Switch. The callback is built with this row's subscription ID, not the
# active-source ID. SubscriptionScanTapRegistry is bound by SubscriptionScanRowUi.
const_row_click = row_anchor
if const_row_click not in ubody:
    raise SystemExit("SubscriptionRow callsite for full-row tap not found")
tap_callback = """    move-object/from16 v39, v2
    new-instance v38, Lcom/vlessforu/vpn/ui/SubscriptionScanTapCallback;
    invoke-direct/range {v38 .. v39}, Lcom/vlessforu/vpn/ui/SubscriptionScanTapCallback;-><init>(Lcom/vlessforu/vpn/data/Subscription;)V
    move-object/from16 v5, v38

"""
ubody=ubody.replace(const_row_click,tap_callback+const_row_click,1)
ui=ui[:ua]+ubody+ui[ub:]

# E. Bind the Switch's remembered Compose state by subscription ID. The row
# click callback updates this exact MutableState and the persistent scan flag.
scan_ui_path=find("com/vlessforu/vpn/ui/SubscriptionScanRowUi.smali")
scan_ui=scan_ui_path.read_text(encoding="utf-8")
bind_anchor="    check-cast v1, Landroidx/compose/runtime/MutableState;"
bind_code="""    check-cast v1, Landroidx/compose/runtime/MutableState;
    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v6
    invoke-static {v6, v1}, Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;->bind(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V"""
if "SubscriptionScanTapRegistry;->bind" not in scan_ui:
    if scan_ui.count(bind_anchor)!=1:
        raise SystemExit("Switch remembered-state bind anchor not unique")
    scan_ui=scan_ui.replace(bind_anchor,bind_code,1)
scan_ui_path.write_text(scan_ui,encoding="utf-8")

# F. Shared registry and Function0 adapter for the row's existing clickable.
smali_dir=scan_ui_path.parent
registry=smali_dir/"SubscriptionScanTapRegistry.smali"
registry.write_text(""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;
.super Ljava/lang/Object;
.field private static final states:Ljava/util/HashMap;
.method static constructor <clinit>()V
    .locals 1
    new-instance v0, Ljava/util/HashMap;
    invoke-direct {v0}, Ljava/util/HashMap;-><init>()V
    sput-object v0, Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;->states:Ljava/util/HashMap;
    return-void
.end method
.method public static bind(Ljava/lang/String;Landroidx/compose/runtime/MutableState;)V
    .locals 1
    sget-object v0, Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;->states:Ljava/util/HashMap;
    invoke-virtual {v0, p0, p1}, Ljava/util/HashMap;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
    return-void
.end method
.method public static toggle(Ljava/lang/String;)V
    .locals 3
    sget-object v0, Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;->states:Ljava/util/HashMap;
    invoke-virtual {v0, p0}, Ljava/util/HashMap;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroidx/compose/runtime/MutableState;
    if-eqz v0, :tap_done
    invoke-interface {v0}, Landroidx/compose/runtime/State;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/Boolean;
    invoke-virtual {v1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v1
    xor-int/lit8 v1, v1, 0x1
    invoke-static {p0, v1}, Lcom/vlessforu/vpn/data/SubscriptionScanStore;->setEnabled(Ljava/lang/String;Z)V
    invoke-static {v1}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v2
    invoke-interface {v0, v2}, Landroidx/compose/runtime/MutableState;->setValue(Ljava/lang/Object;)V
    :tap_done
    return-void
.end method
""",encoding="utf-8")
callback=smali_dir/"SubscriptionScanTapCallback.smali"
callback.write_text(""".class public final Lcom/vlessforu/vpn/ui/SubscriptionScanTapCallback;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final subscription:Lcom/vlessforu/vpn/data/Subscription;
.method public constructor <init>(Lcom/vlessforu/vpn/data/Subscription;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanTapCallback;->subscription:Lcom/vlessforu/vpn/data/Subscription;
    return-void
.end method
.method public final invoke()Ljava/lang/Object;
    .locals 1
    iget-object v0, p0, Lcom/vlessforu/vpn/ui/SubscriptionScanTapCallback;->subscription:Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    invoke-static {v0}, Lcom/vlessforu/vpn/ui/SubscriptionScanTapRegistry;->toggle(Ljava/lang/String;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
""",encoding="utf-8")

ui=ui[:ua]+ubody+ui[ub:]
# The generated lambda is the final method in this class. Preserve its method
# terminator explicitly because some Apktool builds omit it in the source blob.
if not ui.rstrip().endswith(".end method"):
    ui=ui.rstrip()+"\n.end method\n"
ui_path.write_text(ui,encoding="utf-8")

# Fail closed on all three fixes.
main=main_path.read_text(encoding="utf-8")
_,_,scan=region(main,scan_sig)
assert "ServerRepository;->rebuildScanPool()V" in scan
assert "ServerRepository;->getAllSubscriptionServers()Ljava/util/List;" in scan
assert "ServerRepository;->getUsable()Ljava/util/List;" not in scan
repo=repo_path.read_text(encoding="utf-8")
_,_,source_view=region(repo,servers_sig)
for token in ("getAllSourceSubscriptions()Ljava/util/List;","servers_source_loop",
              "SubscriptionPoolProfile;->sanitizeSourceServers"):
    assert token in source_view
for forbidden in ("SubscriptionStore;->getActive()","SubscriptionStore;->get(Ljava/lang/String;)","ServerRepository;->_servers"):
    assert forbidden not in source_view
ui=ui_path.read_text(encoding="utf-8")
row_call=ui.find(row_anchor)
if row_call<0:
    raise SystemExit("SubscriptionRow callsite missing after patch")
row_start=ui.rfind(".method ",0,row_call)
row_end=ui.find(".end method",row_call)
row=ui[row_start:row_end]
assert "ServerRepository;->serversOf(Ljava/lang/String;)Ljava/util/List;" in row
assert "move-result-object v39" in row
assert "move-result v3" in row  # existing Compose Boolean flow remains intact
assert "SubscriptionScanTapCallback;-><init>(Lcom/vlessforu/vpn/data/Subscription;)V" in row
assert "SubscriptionScanTapRegistry;->bind" in scan_ui_path.read_text(encoding="utf-8")
assert "SubscriptionScanTapRegistry;->toggle" in callback.read_text(encoding="utf-8")
assert "Subscription;->getServerCount()I" not in row
assert "f$9:I" not in row
print("STAGE16_OK: 3.1.1 scan input restored through getUsable after fresh pool rebuild; exact per-source counts; row tap and Switch share state")
