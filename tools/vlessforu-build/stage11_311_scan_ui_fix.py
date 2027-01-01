#!/usr/bin/env python3
"""Stage 11: restore 3.1.1 multi-source scan semantics and isolate per-row UI state."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not smali_dirs:
    raise SystemExit("No decoded smali directories")

def find(rel):
    matches = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one {rel}; found {matches}")
    return matches[0]

def method_region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit(f"Method missing: {signature}")
    return a, b, src[a:b]

# 1) Match the proven 3.1.1 scan entry: rebuild the aggregate synchronously and
# pass the repository's current eligible pool, never the caller's stale snapshot.
main_path = find("com/vlessforu/vpn/ui/MainViewModel.smali")
main = main_path.read_text(encoding="utf-8")
sig = ".method public final testPingAll(Ljava/util/List;)V"
a, b, body = method_region(main, sig)
if "STAGE11_FRESH_SCAN_POOL" not in body:
    anchor = sig + "\n    .locals 3"
    if body.count(anchor) != 1:
        raise SystemExit("testPingAll register layout changed")
    insert = anchor + """
    # STAGE11_FRESH_SCAN_POOL: same principle as confirmed VFU 3.1.1.
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getUsable()Ljava/util/List;
    move-result-object p1
"""
    body = body.replace(anchor, insert, 1)
    main = main[:a] + body + main[b:]
    main_path.write_text(main, encoding="utf-8")

# 2) Give each subscription row its own remembered Compose group. The old
# constant group key could let LazyColumn item reuse carry one source's switch
# state into another when the active source changes or the list is recomposed.
row_path = find("com/vlessforu/vpn/ui/SubscriptionScanRowUi.smali")
row = row_path.read_text(encoding="utf-8")
show_sig = ".method public static show(Lcom/vlessforu/vpn/data/Subscription;Landroidx/compose/runtime/GapComposer;)V"
a, b, body = method_region(row, show_sig)
old = """    const v0, 0x53a1b20a
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V"""
new = """    invoke-virtual {p0}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v0
    invoke-virtual {v0}, Ljava/lang/String;->hashCode()I
    move-result v0
    const v2, 0x53a1b20a
    xor-int/2addr v0, v2
    invoke-virtual {p1, v0}, Landroidx/compose/runtime/GapComposer;->startReplaceGroup(I)V"""
if "getId()Ljava/lang/String;" not in body:
    if body.count(old) != 1:
        raise SystemExit("SubscriptionScanRowUi Compose group anchor changed")
    body = body.replace(old, new, 1)
    row = row[:a] + body + row[b:]
    row_path.write_text(row, encoding="utf-8")

# 3) Resolve a displayed subscription's server list by the requested source ID,
# not by whichever source happens to be active. This keeps per-source views
# independent from the aggregate scan pool and correctly resolves builtin too.
repo_path = find("com/vlessforu/vpn/data/ServerRepository.smali")
repo = repo_path.read_text(encoding="utf-8")
servers_sig = ".method public static serversOf(Ljava/lang/String;)Ljava/util/List;"
a, b, body = method_region(repo, servers_sig)
replacement = r""".method public static serversOf(Ljava/lang/String;)Ljava/util/List;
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
if "servers_source_loop" not in body:
    repo = repo[:a] + replacement + repo[b + len(".end method"):]
    repo_path.write_text(repo, encoding="utf-8")

# Fail closed: verify the scan entry is refreshed, row state is source-keyed,
# and source views resolve by requested ID while still excluding local tunnels.
main = main_path.read_text(encoding="utf-8")
_, _, scan = method_region(main, sig)
assert "STAGE11_FRESH_SCAN_POOL" in scan
assert "ServerRepository;->rebuildScanPool()V" in scan
assert "ServerRepository;->getUsable()Ljava/util/List;" in scan
row = row_path.read_text(encoding="utf-8")
_, _, show = method_region(row, show_sig)
assert "Subscription;->getId()Ljava/lang/String;" in show
assert "String;->hashCode()I" in show
assert "xor-int/2addr v0, v2" in show
repo = repo_path.read_text(encoding="utf-8")
_, _, servers = method_region(repo, servers_sig)
for token in ("getAllSourceSubscriptions()Ljava/util/List;", "servers_source_loop",
              "SubscriptionPoolProfile;->sanitizeSourceServers",
              "localServers()Ljava/util/List;"):
    assert token in servers, token
assert "SubscriptionStore;->getActive()" not in servers
assert "SubscriptionStore;->get(Ljava/lang/String;)" not in servers
print("STAGE11_311_SCAN_UI_OK: fresh aggregate scan input; per-subscription Compose state; exact source-local server list lookup")
