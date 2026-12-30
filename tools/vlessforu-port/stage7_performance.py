#!/usr/bin/env python3
"""Stage 7 conservative scanner speed-up: larger warm race and shorter failover waits."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()

# Expand only the existing warm-candidate cap, preserving its ordering and full fallback pool.
p=root/"smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
s=p.read_text(encoding="utf-8")
sig=".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;"
a=s.find(sig); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("warmCandidates method missing")
body=s[a:b]
old="    const/4 p0, 0x4\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 p0, 0x8\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if body.count(old)==1: body=body.replace(old,new,1)
elif body.count(new)==1: print("warm shortlist already 8")
else: raise SystemExit(f"warmCandidates expected take(4), found old={body.count(old)} new={body.count(new)}")
s=s[:a]+body+s[b:]; p.write_text(s,encoding="utf-8")

# Reduce only the known failover backoff tiers from 0/5/10s to 0/2/4s.
# Probe timeouts and Cloudflare secondary fallback remain untouched to avoid false negatives.
a=s.find(".method static constructor <clinit>()V"); b=s.find(".end method",a)
if a<0 or b<0: raise SystemExit("VlessForUVpnService clinit missing")
cl=s[a:b]
oldarr="    :array_0\n    .array-data 8\n        0x0\n        0x1388\n        0x2710\n    .end array-data"
newarr="    :array_0\n    .array-data 8\n        0x0\n        0x7d0\n        0xfa0\n    .end array-data"
if cl.count(oldarr)!=1:
    if cl.count(newarr)==1: print("backoff already 0/2/4s")
    else: raise SystemExit(f"expected exact 0/5/10s backoff array, found {cl.count(oldarr)}")
else:
    cl=cl.replace(oldarr,newarr,1)
    s=s[:a]+cl+s[b:]; p.write_text(s,encoding="utf-8")

check=p.read_text(encoding="utf-8")
a=check.find(sig); b=check.find(".end method",a); body=check[a:b]
assert "const/16 p0, 0x8" in body and "take(ILjava/util/List;)" in body
a=check.find(".method static constructor <clinit>()V"); b=check.find(".end method",a); cl=check[a:b]
assert newarr in cl
assert "0x1388" not in cl and "0x2710" not in cl
print("STAGE7_PERFORMANCE_OK: warm shortlist 4->8; failover delays 0/5/10s->0/2/4s; probe deadlines unchanged")
