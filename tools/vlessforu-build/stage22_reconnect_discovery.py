#!/usr/bin/env python3
"""Stage 22: distinguish real offline from blocked probes and widen live failover discovery."""
from pathlib import Path
import sys

root=Path(sys.argv[1]).resolve()
dirs=[p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

def find_one(rel):
    hits=[d/rel for d in dirs if (d/rel).is_file()]
    if len(hits)!=1:
        raise SystemExit(f"Expected exactly one {rel}, found {len(hits)}")
    return hits[0]

def get_method(src, sig):
    a=src.find(sig)
    b=src.find(".end method",a)
    if a<0 or b<0:
        raise SystemExit("Missing method: "+sig)
    return a,b,src[a:b]

# A failed public connectivity probe is not proof that the physical bearer is
# absent. If Android still reports a physical network, classify it LIMITED so
# VPN server discovery can continue instead of entering the hard OFFLINE gate.
np=find_one("com/vlessforu/vpn/net/NetworkProbe.smali")
s=np.read_text(encoding="utf-8")
sig=".method public final refresh(Lkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Enum;"
a,b,body=get_method(s,sig)
start=body.find("    sget-object v1, Lcom/vlessforu/vpn/net/Observation;->OFFLINE:Lcom/vlessforu/vpn/net/Observation;")
if start<0:
    raise SystemExit("NetworkProbe OFFLINE observation not found")
end_marker="    goto/16 :goto_7"
end=body.find(end_marker,start)
if end<0:
    raise SystemExit("NetworkProbe OFFLINE state transition end not found")
end+=len(end_marker)
block=body[start:end]
if "if-ne p0, v1, :cond_9" not in block or "NetworkCondition;->OFFLINE" not in block:
    raise SystemExit("NetworkProbe OFFLINE transition shape changed; refusing patch")
if ":vfu_physical_offline" not in block:
    replacement="""    sget-object v1, Lcom/vlessforu/vpn/net/Observation;->OFFLINE:Lcom/vlessforu/vpn/net/Observation;
    if-ne p0, v1, :cond_9
    # Probe failed but Android still sees a physical bearer: classify LIMITED.
    if-eqz v4, :vfu_physical_offline
    sget-object p0, Lcom/vlessforu/vpn/net/NetworkCondition;->LIMITED:Lcom/vlessforu/vpn/net/NetworkCondition;
    invoke-virtual {v6}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    invoke-virtual {v6, v7, p0}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    goto/16 :goto_7
    :vfu_physical_offline
    sget-object p0, Lcom/vlessforu/vpn/net/NetworkCondition;->OFFLINE:Lcom/vlessforu/vpn/net/NetworkCondition;
    invoke-virtual {v6}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    invoke-virtual {v6, v7, p0}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
    goto/16 :goto_7"""
    body=body[:start]+replacement+body[end:]
    s=s[:a]+body+s[b:]
    np.write_text(s,encoding="utf-8")
else:
    if "if-eqz v4, :vfu_physical_offline" not in block or "NetworkCondition;->LIMITED" not in block:
        raise SystemExit("Partial Stage 22 network classification found")
    print("NetworkProbe physical-bearer classification already applied")

# Shorten failed-server exclusion from 10 minutes to 90 seconds. A node
# rejected during a carrier outage can be re-tested soon after recovery.
svc=find_one("com/vlessforu/vpn/service/VlessForUVpnService.smali")
s=svc.read_text(encoding="utf-8")
sig=".method public final recentlyFailedIds()Ljava/util/Set;"
a,b,body=get_method(s,sig)
old="    const-wide/32 v2, 0x927c0"
new="    const-wide/32 v2, 0x15f90"
if old in body:
    body=body.replace(old,new,1)
elif new not in body:
    raise SystemExit("recentlyFailedIds cooldown anchor changed")
s=s[:a]+body+s[b:]
svc.write_text(s,encoding="utf-8")

# Expand the existing warm shortlist from Stage 8's 8 to 12.
s=svc.read_text(encoding="utf-8")
sig=".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;"
a,b,body=get_method(s,sig)
old="    const/16 p0, 0x8\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 p0, 0xc\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if old in body:
    body=body.replace(old,new,1)
elif "const/16 p0, 0xc" not in body:
    raise SystemExit("Stage 8 warm shortlist (8) anchor changed")
s=s[:a]+body+s[b:]
svc.write_text(s,encoding="utf-8")

# Expand the first measured failover wave from 10 to 14. Probe concurrency
# stays at four, so more candidates are covered without increasing thread load.
race=find_one("com/vlessforu/vpn/service/VlessForUVpnService$establishPrimary$2.smali")
s=race.read_text(encoding="utf-8")
sig=".method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;"
a,b,body=get_method(s,sig)
old="    const/16 v0, 0xa\n\n    .line 898\n    invoke-static {v0, v3}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 v0, 0xe\n\n    .line 898\n    invoke-static {v0, v3}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if old in body:
    body=body.replace(old,new,1)
elif "const/16 v0, 0xe" not in body:
    raise SystemExit("First failover measured wave (10) anchor changed")
s=s[:a]+body+s[b:]
race.write_text(s,encoding="utf-8")

# Postflight assertions: subscription filters, TUN lifecycle, retry backoff
# and native probe concurrency remain unchanged.
nptext=np.read_text(encoding="utf-8")
_,_,refresh=get_method(nptext,".method public final refresh(Lkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Enum;")
assert "if-eqz v4, :vfu_physical_offline" in refresh
assert "NetworkCondition;->LIMITED" in refresh and "NetworkCondition;->OFFLINE" in refresh
svctext=svc.read_text(encoding="utf-8")
_,_,failed=get_method(svctext,".method public final recentlyFailedIds()Ljava/util/Set;")
assert "0x15f90" in failed and "0x927c0" not in failed
_,_,warm=get_method(svctext,".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;")
assert "const/16 p0, 0xc" in warm
_,_,cl=get_method(svctext,".method static constructor <clinit>()V")
assert "0x1388" in cl and "0x2710" in cl
rtext=race.read_text(encoding="utf-8")
_,_,race_body=get_method(rtext,".method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;")
assert "const/16 v0, 0xe" in race_body
print("STAGE22_RECONNECT_DISCOVERY_OK: physical bearer prevents false OFFLINE; failed-server cooldown 90s; warm shortlist 12; first measured wave 14; native probe concurrency and retry backoff unchanged")
