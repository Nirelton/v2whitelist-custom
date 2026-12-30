#!/usr/bin/env python3
"""Stage 8: warm-first selection with stable 2.1.1 retry and probe settings."""
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()

# The 2.1.1/3.1.c optimizer used an eight-server warm shortlist. Keep this early
# shortlist, but never truncate the complete fallback candidate pool.
p=root/"smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
s=p.read_text(encoding="utf-8")
sig=".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;"
a=s.find(sig); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("warmCandidates method missing")
body=s[a:b]
old="    const/4 p0, 0x4\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 p0, 0x8\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if body.count(old)==1:
    body=body.replace(old,new,1)
elif body.count(new)==1:
    print("warm shortlist already 8")
else:
    raise SystemExit("warmCandidates expected exactly take(4) or take(8)")
s=s[:a]+body+s[b:]
p.write_text(s,encoding="utf-8")

# Revert unvalidated aggressive failover timing to the stable 0/5/10 second cadence.
a=s.find(".method static constructor <clinit>()V"); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("VlessForUVpnService clinit missing")
cl=s[a:b]
stable="    :array_0\n    .array-data 8\n        0x0\n        0x1388\n        0x2710\n    .end array-data"
fast="    :array_0\n    .array-data 8\n        0x0\n        0x7d0\n        0xfa0\n    .end array-data"
if fast in cl:
    cl=cl.replace(fast,stable,1)
    s=s[:a]+cl+s[b:]
elif stable not in cl:
    raise SystemExit("Retry array is neither 0/2/4 nor 0/5/10 seconds")
p.write_text(s,encoding="utf-8")

# Restore the known probe semaphore to 9; 12 was an unmeasured mobile-network guess.
tp=root/"smali/com/vlessforu/vpn/servers/ServerTester.smali"
ts=tp.read_text(encoding="utf-8")
ta=ts.find(".method static constructor <clinit>()V"); tb=ts.find(".end method",ta)
if ta<0 or tb<0: raise SystemExit("ServerTester clinit missing")
tcl=ts[ta:tb]
if "    const/16 v1, 0xc" in tcl:
    tcl=tcl.replace("    const/16 v1, 0xc","    const/16 v1, 0x9",1)
elif "    const/16 v1, 0x9" not in tcl:
    raise SystemExit("Expected probe semaphore value 9 or 12")
ts=ts[:ta]+tcl+ts[tb:]
tp.write_text(ts,encoding="utf-8")

# Fail-closed checks.
s=p.read_text(encoding="utf-8")
a=s.find(sig); b=s.find(".end method",a)
assert "const/16 p0, 0x8" in s[a:b]
a=s.find(".method static constructor <clinit>()V"); b=s.find(".end method",a)
assert stable in s[a:b] and fast not in s[a:b]
ts=tp.read_text(encoding="utf-8")
ta=ts.find(".method static constructor <clinit>()V"); tb=ts.find(".end method",ta)
assert "const/16 v1, 0x9" in ts[ta:tb] and "const/16 v1, 0xc" not in ts[ta:tb]
print("STAGE8_PERFORMANCE_OK: warm shortlist 4->8; retry 0/5/10s; probe concurrency 9; probe deadlines unchanged")
