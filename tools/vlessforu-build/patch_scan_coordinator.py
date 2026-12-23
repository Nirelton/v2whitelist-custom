#!/usr/bin/env python3
"""Keep scan-all ping writes isolated per source subscription and protect the phantom pool."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
matches = list(root.glob("smali*/com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali"))
if not matches:
    raise SystemExit("Missing MainViewModel$addTunnels$2.smali")
p = matches[0]
s = p.read_text(encoding="utf-8")

flush_sig = ".method public static final invokeSuspend$flush(Ljava/util/concurrent/ConcurrentHashMap;)V"
a = s.find(flush_sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("Scanner flush method not found")
body = s[a:b]
call = "    invoke-static {v0, p0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePings(Ljava/util/Map;Z)V"
fanout = call + """
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v1
    if-eqz v1, :scan_all_flush_done
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :scan_all_flush_done"""
if "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in body:
    if body.count(call) != 1:
        raise SystemExit("Scanner flush updatePings call changed")
    body = body.replace(call, fanout, 1)
    s = s[:a] + body + s[b:]

# The coroutine finalizer normally writes the active subscription's current list.
# In scan-all mode that list is the synthetic pool, so it must never be persisted there.
if "scan_all_skip_final_persist" not in s:
    active_call = "invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;"
    active_at = s.rfind(active_call)
    if active_at < 0:
        raise SystemExit("Scanner final active-subscription lookup not found")
    start_at = s.rfind(":try_start_3", 0, active_at)
    end_at = s.find(":try_end_3", active_at)
    if start_at < 0 or end_at < 0:
        raise SystemExit("Scanner final persist try-region not found")
    start_line_end = s.find("\n", start_at)
    if start_line_end < 0 or start_line_end > active_at:
        raise SystemExit("Scanner final try-start label malformed")
    guard = """
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-nez v0, :scan_all_skip_final_persist
    """
    s = s[:start_line_end + 1] + guard + s[start_line_end + 1:]
    end_at = s.find(":try_end_3", start_line_end + len(guard))
    if end_at < 0:
        raise SystemExit("Scanner final try-end label disappeared")
    s = s[:end_at] + ":scan_all_skip_final_persist\n    " + s[end_at:]

# Fail closed on malformed injection: branch and getActive must be separate smali instructions.
guard_at = s.find("if-nez v0, :scan_all_skip_final_persist")
if guard_at < 0:
    raise SystemExit("Finalizer guard missing")
guard_end = s.find("\n", guard_at)
if guard_end < 0 or s[guard_at:guard_end].strip() != "if-nez v0, :scan_all_skip_final_persist":
    raise SystemExit("Finalizer guard has trailing instruction text")
active_after = s.find("invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()", guard_end)
label_at = s.find(":scan_all_skip_final_persist", active_after)
if active_after < 0 or label_at < 0 or active_after > label_at:
    raise SystemExit("Active subscription persist block is not guarded")
flush_start = s.find(flush_sig)
flush_end = s.find(".end method", flush_start)
if "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in s[flush_start:flush_end]:
    raise SystemExit("Per-subscription ping fan-out missing from scanner flush")

p.write_text(s, encoding="utf-8")
print("Scanner flush fans ping results back to source subscriptions; phantom list is never persisted as the active source.")
