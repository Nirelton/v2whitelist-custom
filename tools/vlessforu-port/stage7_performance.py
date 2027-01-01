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

# Preserve 2.1.1/3.1.c last-known-good server IDs after namespacing. Older IDs
# are plain profile IDs; current pool IDs are __pool__:<source>:<profile>.
# Matching the legacy suffix restores the warm-start path after upgrading.
profile=root/"smali/com/vlessforu/vpn/data/SubscriptionPoolProfile.smali"
ps=profile.read_text(encoding="utf-8")
helper=""".method public static matchesStoredId(Ljava/lang/String;Ljava/lang/String;)Z
    .locals 3
    invoke-virtual {p0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-nez v0, :match_yes
    const-string v0, "__pool__:"
    invoke-virtual {p0, v0}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v0
    if-eqz v0, :match_no
    new-instance v0, Ljava/lang/StringBuilder;
    const-string v1, ":"
    invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V
    invoke-virtual {v0, p1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v0
    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    invoke-virtual {p0, v0}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z
    move-result v0
    return v0
    :match_yes
    const/4 v0, 0x1
    return v0
    :match_no
    const/4 v0, 0x0
    return v0
.end method
"""
if "matchesStoredId(Ljava/lang/String;Ljava/lang/String;)Z" not in ps:
    pos=ps.rfind(".end method")
    if pos<0: raise SystemExit("SubscriptionPoolProfile method boundary missing")
    ps=ps[:pos+len(".end method")]+ "\n"+helper+ps[pos+len(".end method"):]
profile.write_text(ps,encoding="utf-8")

# Replace exact old ID equality in warmCandidates with legacy-aware pool matching.
a=s.find(sig); b=s.find(".end method",a)
body=s[a:b]
oldcmp="    invoke-static {v8, v3}, Lkotlin/jvm/internal/Intrinsics;->areEqual(Ljava/lang/Object;Ljava/lang/Object;)Z"
newcmp="    invoke-static {v8, v3}, Lcom/vlessforu/vpn/data/SubscriptionPoolProfile;->matchesStoredId(Ljava/lang/String;Ljava/lang/String;)Z"
if body.count(oldcmp)==1:
    body=body.replace(oldcmp,newcmp,1)
elif body.count(newcmp)==1:
    print("legacy warm-ID matching already installed")
else:
    raise SystemExit("warmCandidates exact ID comparison anchor changed")
s=s[:a]+body+s[b:]
p.write_text(s,encoding="utf-8")

# Extend last-good age from 6h to 24h; only the first eight warm candidates are
# attempted before the unchanged full fallback pool, so stale entries are bounded.
a=s.find(sig); b=s.find(".end method",a)
body=s[a:b]
oldttl="    const-wide/32 v5, 0x1499700"
newttl="    const-wide/32 v5, 0x5265c00"
if body.count(oldttl)==1:
    body=body.replace(oldttl,newttl,1)
elif body.count(newttl)==1:
    print("warm history TTL already 24h")
else:
    raise SystemExit("warmCandidates 6h TTL anchor changed")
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

# Keep native Go/JNI probe fan-out conservative. The Android crash reports
# point into Go runtime timer creation; four concurrent native probes reduce
# thread/timer pressure while keeping batch scanning enabled.
tp=root/"smali/com/vlessforu/vpn/servers/ServerTester.smali"
ts=tp.read_text(encoding="utf-8")
ta=ts.find(".method static constructor <clinit>()V"); tb=ts.find(".end method",ta)
if ta<0 or tb<0: raise SystemExit("ServerTester clinit missing")
tcl=ts[ta:tb]
if "    const/16 v1, 0xc" in tcl:
    tcl=tcl.replace("    const/16 v1, 0xc","    const/16 v1, 0x4",1)
elif "    const/16 v1, 0x9" in tcl:
    tcl=tcl.replace("    const/16 v1, 0x9","    const/16 v1, 0x4",1)
elif "    const/16 v1, 0x4" not in tcl:
    raise SystemExit("Expected probe semaphore value 4, 9 or 12")
ts=ts[:ta]+tcl+ts[tb:]
tp.write_text(ts,encoding="utf-8")

# Fail-closed checks.
s=p.read_text(encoding="utf-8")
a=s.find(sig); b=s.find(".end method",a)
assert "const/16 p0, 0x8" in s[a:b]
assert "SubscriptionPoolProfile;->matchesStoredId(Ljava/lang/String;Ljava/lang/String;)Z" in s[a:b]
assert "const-wide/32 v5, 0x5265c00" in s[a:b]
profile_text=profile.read_text(encoding="utf-8")
assert ".method public static matchesStoredId(Ljava/lang/String;Ljava/lang/String;)Z" in profile_text
a=s.find(".method static constructor <clinit>()V"); b=s.find(".end method",a)
assert stable in s[a:b] and fast not in s[a:b]
ts=tp.read_text(encoding="utf-8")
ta=ts.find(".method static constructor <clinit>()V"); tb=ts.find(".end method",ta)
assert "const/16 v1, 0x4" in ts[ta:tb] and "const/16 v1, 0x9" not in ts[ta:tb] and "const/16 v1, 0xc" not in ts[ta:tb]
print("STAGE8_PERFORMANCE_OK: warm shortlist 4->8; legacy 3.1.c warm IDs mapped; history TTL 6h->24h; retry 0/5/10s; native probe concurrency 4; probe deadlines unchanged")
