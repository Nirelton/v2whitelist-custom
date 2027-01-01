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

# A. Do not feed getUsable() into the subscription scan: it joins _own (the
# currently active source) with _servers (the aggregate pool). That re-injects
# the active subscription and can make it dominate scan order/counts. Use only
# the explicit pool built from enabled source subscriptions.
main_path=find("com/vlessforu/vpn/ui/MainViewModel.smali")
main=main_path.read_text(encoding="utf-8")
scan_sig=".method public final testPingAll(Ljava/util/List;)V"
a,b,body=region(main,scan_sig)
old="""    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getUsable()Ljava/util/List;
    move-result-object p1"""
new="""    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getAllSubscriptionServers()Ljava/util/List;
    move-result-object p1"""
if old in body:
    body=body.replace(old,new,1)
elif "getAllSubscriptionServers()Ljava/util/List;" not in body:
    raise SystemExit("testPingAll pool input anchor missing")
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
ui_sig=".method public final invoke(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;"
ua,ub,ubody=region(ui,ui_sig)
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

count_instructions=[
"invoke-virtual {v2}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;",
"move-result-object v3",
"iget-object v4, v11, Lcom/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0;->f$8:Ljava/lang/String;",
"invoke-static {v3, v4}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z",
"move-result v3",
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
ui=ui[:ua]+ubody+ui[ub:]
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
_,_,row=region(ui,ui_sig)
assert "clickable-oSLSa3U$default" not in row
assert "move-object v2, v7" in row
assert "ServerRepository;->serversOf(Ljava/lang/String;)Ljava/util/List;" in row
assert "move-result-object v39" in row
assert "move-result-object v3" in row  # existing Compose Boolean flow remains intact
assert "Subscription;->getServerCount()I" not in row
assert "f$9:I" not in row
print("STAGE14_OK: scan uses enabled-source pool only; subscription rows passive; exact per-source server counts; custom and builtin views resolve by source ID")
