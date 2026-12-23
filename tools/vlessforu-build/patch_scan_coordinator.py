#!/usr/bin/env python3
"""Route scan-all ping batches back to their original subscription stores."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
p = root / "smali/com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali"
if not p.exists():
    raise SystemExit("Missing MainViewModel$addTunnels$2.smali")
s = p.read_text(encoding="utf-8")

a = s.find(".method public static final invokeSuspend$flush(Ljava/util/concurrent/ConcurrentHashMap;)V")
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("Scanner flush method not found")
body = s[a:b]
call = "    invoke-static {v0, p0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePings(Ljava/util/Map;Z)V"
if "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in body:
    if call not in body:
        raise SystemExit("Scanner flush updatePings call changed")
    inject = call + """
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v1
    if-eqz v1, :scan_all_flush_done
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :scan_all_flush_done"""
    body = body.replace(call, inject, 1)
    s = s[:a] + body + s[b:]

# The original finalizer persists getCurrent() to the active subscription.
# In shared-pool mode getCurrent() is the aggregate, so that would overwrite the
# active subscription with every subscription's servers. Each flush has already
# persisted its batch to the owning stores; skip only this active-only final write.
needle = """    :try_start_3
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent()Ljava/util/List;
    move-result-object v4
    invoke-static {v0, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V
    :try_end_3"""
replacement = """    :try_start_3
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-nez v0, :scan_all_skip_final_persist
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->getCurrent()Ljava/util/List;
    move-result-object v4
    invoke-static {v0, v4}, Lcom/vlessforu/vpn/data/ServerRepository;->persist(Lcom/vlessforu/vpn/data/Subscription;Ljava/util/List;)V
    :scan_all_skip_final_persist
    :try_end_3"""
if "scan_all_skip_final_persist" not in s:
    if needle not in s:
        raise SystemExit("Scanner final active-only persist block changed")
    s = s.replace(needle, replacement, 1)

p.write_text(s, encoding="utf-8")
print("Scan-all results now update each source subscription per scanner flush; aggregate is never written into active subscription.")
