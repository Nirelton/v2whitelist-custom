#!/usr/bin/env python3
"""Make watchdog failover more tolerant of transient packet loss on slow links."""
from pathlib import Path
import sys

target = Path(sys.argv[1]) / "smali/okhttp3/ConnectionPool.smali"
if not target.exists():
    raise SystemExit("Missing watchdog health tracker: " + str(target))

source = target.read_text(encoding="utf-8")
signature = ".method public declared-synchronized isUnhealthy(Ljava/lang/String;)Z"
start = source.find(signature)
if start < 0:
    raise SystemExit("isUnhealthy method not found")
end = source.find(".end method", start)
if end < 0:
    raise SystemExit("isUnhealthy terminator not found")
body = source[start:end]

old_consecutive = "    const/4 v3, 0x2\n\n    .line 82"
new_consecutive = "    const/4 v3, 0x3\n\n    .line 82"
old_total = "    const/4 p1, 0x3\n\n    .line 128"
new_total = "    const/4 p1, 0x4\n\n    .line 128"

if new_consecutive in body and new_total in body:
    print("Watchdog hysteresis already patched")
elif body.count(old_consecutive) == 1 and body.count(old_total) == 1:
    body = body.replace(old_consecutive, new_consecutive, 1)
    body = body.replace(old_total, new_total, 1)
    target.write_text(source[:start] + body + source[end:], encoding="utf-8")
    print("Watchdog now requires 3 consecutive failures or 4 failures in the 6-sample window")
else:
    raise SystemExit("Unexpected isUnhealthy thresholds; refusing unsafe patch")

check = target.read_text(encoding="utf-8")
check_start = check.find(signature)
check_body = check[check_start:check.find(".end method", check_start)]
if new_consecutive not in check_body or new_total not in check_body:
    raise SystemExit("Watchdog hysteresis post-patch verification failed")
