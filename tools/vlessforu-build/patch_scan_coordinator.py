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
# updatePings() now performs one source-aware fan-out when ScanAllSubscriptions is enabled.
# Avoid a second identical fan-out from this coordinator flush.
call = "    invoke-static {v0, p0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePings(Ljava/util/Map;Z)V
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v1
    if-eqz v1, :scan_all_flush_done
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :scan_all_flush_done"
if call not in body:
    raise SystemExit("Scanner flush updatePings call changed")

# The original finalizer persists getCurrent() to the active subscription.
# Locate that exact finalizer by its getActive -> getCurrent -> persist sequence.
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

p.write_text(s, encoding="utf-8")
# Fail closed: the branch must be a complete instruction line, and the finalizer label must remain after persist.
if "if-nez v0, :scan_all_skip_final_persist\n" not in s:
    raise SystemExit("Finalizer guard newline validation failed")
if "invoke-static {v0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V" not in s:
    raise SystemExit("Per-subscription ping fan-out missing from scanner flush")
print("Scan-all: each flush fans pings to source subscriptions; aggregate finalizer skips active-subscription persistence.")
