#!/usr/bin/env python3
"""Make the synthetic all-servers row an actual scan mode and keep it unique in Compose."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
def find_smali(rel):
    dex_dirs = [d for d in root.iterdir() if d.is_dir() and d.name.startswith("smali")]
    matches = [d / rel for d in dex_dirs if (d / rel).is_file()]
    if len(matches) != 1:
        recursive = [p for p in root.rglob("*.smali") if p.as_posix().endswith("/" + rel)]
        raise SystemExit(
            "Expected one " + rel +
            "; dex_dirs=" + repr([str(d) for d in dex_dirs]) +
            "; matches=" + repr([str(p) for p in matches]) +
            "; recursive=" + repr([str(p) for p in recursive])
        )
    return matches[0]

def method_region(source, signature):
    a = source.find(signature)
    b = source.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Method not found: " + signature)
    return a, b, source[a:b]

def replace_region(source, a, b, body):
    return source[:a] + body + source[b:]

# 1) Selecting the phantom row must switch the scanner to the aggregate pool.
# setActive() previously rejected "__all_servers__" because it is not a persisted
# Subscription. The UI could show the phantom row while the active subscription
# remained "builtin", so testPingAll() scanned only that one source.
p = find_smali("com/vlessforu/vpn/data/SubscriptionStore.smali")
s = p.read_text(encoding="utf-8")
sig = ".method public static setActive(Ljava/lang/String;)V"
a, b, body = method_region(s, sig)
if "phantom_all_servers_selected" not in body:
    marker = ".method public static setActive(Ljava/lang/String;)V\n    .locals 6"
    if marker not in body:
        raise SystemExit("SubscriptionStore.setActive register layout changed")
    header = marker + """
    const-string v0, "__all_servers__"
    invoke-virtual {p0, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v1
    if-eqz v1, :normal_subscription_selected
    :phantom_all_servers_selected
    const/4 v0, 0x1
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
    return-void
    :normal_subscription_selected
"""
    body = body.replace(marker, header, 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")

# 2) Keep country exclusions active when scanning the aggregate source list.
# getAllSubscriptionServers() intentionally returns the full merged universe;
# apply the current exclusion set at scan time, after all sources are merged.
p = find_smali("com/vlessforu/vpn/ui/MainViewModel.smali")
s = p.read_text(encoding="utf-8")
sig = ".method public final testPingAll()V"
a, b, body = method_region(s, sig)
guard = "    :scan_all_input_ready"
apply_filter = """    :scan_all_input_ready
    sget-object v1, Lcom/vlessforu/vpn/data/ServerRepository;->_excludedCountries:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/util/Set;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/data/ServerRepository;->withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;
    move-result-object v0"""
if "withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;" not in body:
    if body.count(guard) != 1:
        raise SystemExit("testPingAll aggregate filter insertion point changed")
    body = body.replace(guard, apply_filter, 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")


# 3) Capture the exact real subscription list supplied to SubscriptionsSheet.
# This is an independent source of truth if a store Flow has not yet published
# a recent add/remove operation. The repository merges this snapshot with both stores.
scan_all = find_smali("com/vlessforu/vpn/data/ScanAllSubscriptions.smali")
scan_text = scan_all.read_text(encoding="utf-8")
if "sourceSnapshot:Ljava/util/List;" not in scan_text:
    scan_text = scan_text.replace(
        ".field private static final enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;",
        ".field private static final enabledState:Landroidx/compose/runtime/ParcelableSnapshotMutableState;\n.field private static volatile sourceSnapshot:Ljava/util/List;",
        1
    )
set_source = """.method public static setSourceSubscriptions(Ljava/util/List;)V
 .locals 0
 sput-object p0, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->sourceSnapshot:Ljava/util/List;
 return-void
.end method"""
get_source = """.method public static getSourceSubscriptions()Ljava/util/List;
 .locals 1
 sget-object v0, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->sourceSnapshot:Ljava/util/List;
 return-object v0
.end method"""
for signature, body in ((".method public static setSourceSubscriptions(Ljava/util/List;)V", set_source),
                        (".method public static getSourceSubscriptions()Ljava/util/List;", get_source)):
    if signature not in scan_text:
        scan_text += "\n" + body + "\n"
scan_all.write_text(scan_text, encoding="utf-8")

# 4) The repository merges that live UI snapshot after _custom. The synthetic
# row is ignored so recomposition can never turn it into a server source.
repo = find_smali("com/vlessforu/vpn/data/ServerRepository.smali")
repo_text = repo.read_text(encoding="utf-8")
source_sig = ".method public static getAllSourceSubscriptions()Ljava/util/List;"
ra, rb, source_body = method_region(repo_text, source_sig)
if "source_snapshot_loop" not in source_body:
    source_insert = """ :source_snapshot_start
 invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->getSourceSubscriptions()Ljava/util/List;
 move-result-object v1
 if-eqz v1, :source_done
 invoke-interface {v1}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v2
 :source_snapshot_loop
 invoke-interface {v2}, Ljava/util/Iterator;->hasNext()Z
 move-result v3
 if-eqz v3, :source_done
 invoke-interface {v2}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v3
 check-cast v3, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v3}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
 move-result-object v4
 const-string v5, "__all_servers__"
 invoke-virtual {v5, v4}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
 move-result v6
 if-nez v6, :source_snapshot_loop
 # The stores are authoritative; the UI snapshot only fills missing IDs.
 invoke-interface {v0, v4}, Ljava/util/Map;->containsKey(Ljava/lang/Object;)Z
 move-result v6
 if-nez v6, :source_snapshot_loop
 invoke-interface {v0, v4, v3}, Ljava/util/Map;->put(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 goto :source_snapshot_loop
 :source_done"""
    # Insert immediately before the final aggregate-list construction, preserving
    # the loop-end label regardless of whitespace or earlier identical labels.
    final_build = " new-instance v1, Ljava/util/ArrayList;"
    final_at = source_body.rfind(final_build)
    label_at = source_body.rfind(":source_done", 0, final_at)
    if final_at < 0 or label_at < 0:
        raise SystemExit("getAllSourceSubscriptions final list construction anchor changed")
    source_body = source_body[:label_at] + source_insert + source_body[label_at + len(":source_done"):]
    # The custom-store loop must flow into the UI snapshot. Leaving its original
    # jump to :source_done silently skipped the very list that fixes stale stores.
    if "if-eqz v3, :source_done" not in source_body:
        raise SystemExit("Custom-store loop exit branch changed")
    # The first v3 -> source_done branch is the _custom loop exit; route it
    # through the live UI snapshot before creating the final source list.
    source_body = source_body.replace(
        "if-eqz v3, :source_done",
        "if-eqz v3, :source_snapshot_start",
        1
    )
    repo_text = replace_region(repo_text, ra, rb, source_body)
    repo.write_text(repo_text, encoding="utf-8")

# The SubscriptionsSheet argument is the precise visible real-source list. Save it
# before generating the synthetic row's server count and visual entry.
p = find_smali("com/vlessforu/vpn/data/PhantomSubscription.smali")
s = p.read_text(encoding="utf-8")
sig = ".method public static withAllServers(Ljava/util/List;)Ljava/util/List;"
a, b, body = method_region(s, sig)
if "setSourceSubscriptions(Ljava/util/List;)V" not in body:
    marker = ".method public static withAllServers(Ljava/util/List;)Ljava/util/List;\n    .locals 13"
    if marker not in body:
        raise SystemExit("PhantomSubscription method register layout changed")
    body = body.replace(marker, marker + """
    invoke-static {p0}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setSourceSubscriptions(Ljava/util/List;)V
""", 1)
    s = replace_region(s, a, b, body)
    p.write_text(s, encoding="utf-8")

# 3) Make phantom insertion idempotent. Compose can re-enter SubscriptionsSheet
# with the already transformed list; filter existing phantom rows before adding one.
p = find_smali("com/vlessforu/vpn/data/PhantomSubscription.smali")
s = p.read_text(encoding="utf-8")
sig = ".method public static withAllServers(Ljava/util/List;)Ljava/util/List;"
a, b, body = method_region(s, sig)
body = body.replace(".locals 13", ".locals 15", 1)
old = """    invoke-virtual {v3, v4, v2}, Ljava/util/ArrayList;->add(ILjava/lang/Object;)V
    invoke-virtual {v3, p0}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    return-object v3"""
new = """    invoke-virtual {v3, v4, v2}, Ljava/util/ArrayList;->add(ILjava/lang/Object;)V
    invoke-interface {p0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
    move-result-object v13
    :phantom_copy_loop
    invoke-interface {v13}, Ljava/util/Iterator;->hasNext()Z
    move-result v14
    if-eqz v14, :phantom_copy_done
    invoke-interface {v13}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v14
    check-cast v14, Lcom/vlessforu/vpn/data/Subscription;
    invoke-virtual {v14}, Lcom/vlessforu/vpn/data/Subscription;->getId()Ljava/lang/String;
    move-result-object v10
    const-string v12, "__all_servers__"
    invoke-virtual {v12, v10}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v12
    if-eqz v12, :phantom_keep_original
    goto :phantom_copy_loop
    :phantom_keep_original
    invoke-virtual {v3, v14}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :phantom_copy_loop
    :phantom_copy_done
    return-object v3"""
if "phantom_copy_loop" not in body:
    if old not in body:
        raise SystemExit("PhantomSubscription list-copy block changed")
    body = body.replace(old, new, 1)
s = replace_region(s, a, b, body)
p.write_text(s, encoding="utf-8")

# Static checks make the exact failure mode impossible to regress silently.
sub = p = find_smali("com/vlessforu/vpn/data/SubscriptionStore.smali")
sub_text = sub.read_text(encoding="utf-8")
_, _, set_active = method_region(sub_text, sig := ".method public static setActive(Ljava/lang/String;)V")
if "phantom_all_servers_selected" not in set_active and "ScanAllSubscriptions;->setEnabled(Z)V" not in set_active:
    raise SystemExit("Phantom selection does not enable all-subscription mode")

main = find_smali("com/vlessforu/vpn/ui/MainViewModel.smali").read_text(encoding="utf-8")
_, _, scan = method_region(main, ".method public final testPingAll()V")
for token in ("rebuildScanPool()V", "scan_all_input_ready", "withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;", "MainViewModel;->servers:Lkotlinx/coroutines/flow/ReadonlyStateFlow;"):
    if token not in scan:
        raise SystemExit("Aggregate scan filter/shared-pool path missing: " + token)
if "getAllSubscriptionServers()Ljava/util/List;" in scan:
    raise SystemExit("Aggregate list is rebuilt twice instead of using the shared StateFlow")

phantom = find_smali("com/vlessforu/vpn/data/PhantomSubscription.smali").read_text(encoding="utf-8")
_, _, phantom_method = method_region(phantom, ".method public static withAllServers(Ljava/util/List;)Ljava/util/List;")
if "phantom_copy_loop" not in phantom_method or "phantom_copy_done" not in phantom_method:
    raise SystemExit("Phantom row de-duplication missing")
scan_all = find_smali("com/vlessforu/vpn/data/ScanAllSubscriptions.smali").read_text(encoding="utf-8")
if "setSourceSubscriptions(Ljava/util/List;)V" not in scan_all or "getSourceSubscriptions()Ljava/util/List;" not in scan_all:
    raise SystemExit("Live subscription source snapshot API missing")
_, _, source_body = method_region(find_smali("com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8"),
                                  ".method public static getAllSourceSubscriptions()Ljava/util/List;")
if "source_snapshot_loop" not in source_body:
    raise SystemExit("Repository ignores the exact UI subscription source snapshot")
if ":source_custom_loop" not in source_body or ":source_snapshot_start" not in source_body or "if-eqz v3, :source_snapshot_start" not in source_body:
    raise SystemExit("Custom-store loop does not flow into the UI snapshot loop")
if "setSourceSubscriptions(Ljava/util/List;)V" not in phantom_method:
    raise SystemExit("SubscriptionsSheet does not publish its real source list")

print("Selecting 'Все серверы' now enables aggregate scanning; country exclusions are applied to the merged pool; phantom row insertion is idempotent.")
