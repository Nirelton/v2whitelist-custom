#!/usr/bin/env python3
"""Stage 22: distinguish real offline from blocked probes and widen live failover discovery.

Changes are deliberately limited to reconnect/network classification and the
existing candidate-selection path. Subscription eligibility, mode filtering,
TUN lifecycle, probe concurrency and retry backoff remain untouched.
"""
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

# 1) A failed public connectivity probe does not prove the physical bearer is
# absent. If Android still reports a physical network, classify it LIMITED so
# VFU keeps trying VPN servers instead of entering the hard OFFLINE gate.
np=find_one("com/vlessforu/vpn/net/NetworkProbe.smali")
s=np.read_text(encoding="utf-8")
sig=".method public final refresh(Lkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Enum;"
a,b,body=get_method(s,sig)
old="""    sget-object v1, Lcom/vlessforu/vpn/net/Observation;->OFFLINE:Lcom/vlessforu/vpn/net/Observation;

    .line 205
    .line 206
    if-ne p0, v1, :cond_9

    .line 207
    .line 208
    sget-object p0, Lcom/vlessforu/vpn/net/NetworkCondition;->OFFLINE:Lcom/vlessforu/vpn/net/NetworkCondition;

    .line 209
    .line 210
    invoke-virtual {v6}, Ljava/lang/Object;->getClass()Ljava/lang/Class;

    .line 211
    .line 212
    .line 213
    invoke-virtual {v6, v7, p0}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z

    .line 214
    .line 215
    .line 216
    goto/16 :goto_7"""
new="""    sget-object v1, Lcom/vlessforu/vpn/net/Observation;->OFFLINE:Lcom/vlessforu/vpn/net/Observation;

    .line 205
    .line 206
    if-ne p0, v1, :cond_9

    # Android still reports a physical bearer: public probes may be blocked,
    # so keep the network in LIMITED and allow server failover to continue.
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
if body.count(old)!=1:
    raise SystemExit("NetworkProbe OFFLINE transition anchor changed; refusing patch")
body=body.replace(old,new,1)
s=s[:a]+body+s[b:]
np.write_text(s,encoding="utf-8")

# 2) Shorten failed-server exclusion from 10 minutes to 90 seconds. A server
# rejected during a carrier outage can be re-tested shortly after recovery.
svc=find_one("com/vlessforu/vpn/service/VlessForUVpnService.smali")
s=svc.read_text(encoding="utf-8")
sig=".method public final recentlyFailedIds()Ljava/util/Set;"
a,b,body=get_method(s,sig)
old="    const-wide/32 v2, 0x927c0"
new="    const-wide/32 v2, 0x15f90"
if body.count(old)!=1:
    raise SystemExit("recentlyFailedIds 10-minute TTL anchor changed")
body=body.replace(old,new,1)
s=s[:a]+body+s[b:]
svc.write_text(s,encoding="utf-8")

# 3) Widen the existing warm shortlist from 8 to 12 and the first measured
# failover wave from 10 to 14. The probe semaphore remains at 4, preventing
# the native timer/thread pressure that caused earlier crashes.
s=svc.read_text(encoding="utf-8")
sig=".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;"
a,b,body=get_method(s,sig)
old="    const/16 p0, 0x8\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 p0, 0xc\n\n    .line 222\n    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if body.count(old)!=1:
    raise SystemExit("Stage 8 warm shortlist (8) anchor changed")
body=body.replace(old,new,1)
s=s[:a]+body+s[b:]
svc.write_text(s,encoding="utf-8")

race=find_one("com/vlessforu/vpn/service/VlessForUVpnService$establishPrimary$2.smali")
s=race.read_text(encoding="utf-8")
sig=".method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;"
a,b,body=get_method(s,sig)
old="    const/16 v0, 0xa\n\n    .line 898\n    invoke-static {v0, v3}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
new="    const/16 v0, 0xe\n\n    .line 898\n    invoke-static {v0, v3}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
if body.count(old)!=1:
    raise SystemExit("First failover measured wave (10) anchor changed")
body=body.replace(old,new,1)
s=s[:a]+body+s[b:]
race.write_text(s,encoding="utf-8")

# Postflight assertions: no edits to the scanner's subscription predicates,
# TUN teardown, native concurrency or 0/5/10s backoff.
nptext=np.read_text(encoding="utf-8")
_,_,refresh=get_method(nptext,".method public final refresh(Lkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Enum;")
assert "if-eqz v4, :vfu_physical_offline" in refresh
assert refresh.count("NetworkCondition;->LIMITED")>=1
assert refresh.count("NetworkCondition;->OFFLINE")>=1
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
assert "CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;" in race_body
print("STAGE22_RECONNECT_DISCOVERY_OK: physical bearer prevents false OFFLINE; failed-server cooldown 90s; warm shortlist 12; first measured wave 14; native probe concurrency and retry backoff unchanged")
