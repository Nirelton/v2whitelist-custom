#!/usr/bin/env python3
"""Make the synthetic all-servers row an actual scan mode and keep it unique in Compose."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
def find_smali(rel):
    matches = [d / rel for d in root.glob("smali*") if (d / rel).exists()]
    if len(matches) != 1:
        raise SystemExit("Expected one " + rel + "; found " + repr([str(p) for p in matches]))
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
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->setEnabled(Z)V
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
for token in ("getAllSubscriptionServers()Ljava/util/List;", "rebuildScanPool()V", "withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;"):
    if token not in scan:
        raise SystemExit("Aggregate scan filter missing: " + token)

phantom = find_smali("com/vlessforu/vpn/data/PhantomSubscription.smali").read_text(encoding="utf-8")
_, _, phantom_method = method_region(phantom, ".method public static withAllServers(Ljava/util/List;)Ljava/util/List;")
if "phantom_copy_loop" not in phantom_method or "phantom_copy_done" not in phantom_method:
    raise SystemExit("Phantom row de-duplication missing")

print("Selecting 'Все серверы' now enables aggregate scanning; country exclusions are applied to the merged pool; phantom row insertion is idempotent.")
