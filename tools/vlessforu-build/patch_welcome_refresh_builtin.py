#!/usr/bin/env python3
"""Make the first-run welcome refresh target the real built-in feed, never the virtual aggregate."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
matches=[p for d in root.glob("smali*") for p in d.rglob("MainViewModel$refreshSubscription$1.smali")]
if len(matches)!=1:
    raise SystemExit(f"Expected one refresh coroutine, found {matches}")
p=matches[0]
src=p.read_text(encoding="utf-8")
sig=".method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;"
a=src.find(sig); b=src.find(".end method",a)
if a<0 or b<0: raise SystemExit("refreshSubscription coroutine body missing")
body=src[a:b]
old="invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;"
new="invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;"
if body.count(old)!=1:
    raise SystemExit(f"Expected exactly one active-source lookup in welcome refresh coroutine, found {body.count(old)}")
body=body.replace(old,new,1)
if "->getActive()Lcom/vlessforu/vpn/data/Subscription;" in body:
    raise SystemExit("Welcome refresh still targets active/virtual subscription")
if "_welcomeSubUpdated" not in body or "_welcomeUpdateError" not in body:
    raise SystemExit("Welcome completion/error state handling was not preserved")
src=src[:a]+body+src[b:]
p.write_text(src,encoding="utf-8")
print("Welcome/startup subscription refresh now targets SubscriptionStore.builtin(); completion/error state and success callback remain intact.")
