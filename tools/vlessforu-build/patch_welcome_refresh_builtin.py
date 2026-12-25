#!/usr/bin/env python3
"""Always refresh the real built-in feed for first launch, even with cached aggregate servers."""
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

# The ViewModel originally refreshed only when the current server projection
# was empty. Aggregate mode may already contain cached servers from another
# source, which skips the built-in refresh and leaves the welcome dialog waiting.
vm_matches=[p for d in root.glob("smali*") for p in d.rglob("MainViewModel.smali")]
if len(vm_matches)!=1:
    raise SystemExit(f"Expected one MainViewModel.smali, found {vm_matches}")
vm=vm_matches[0]
vm_src=vm.read_text(encoding="utf-8")
init_sig=".method public constructor <init>(Landroid/app/Application;)V"
ia=vm_src.find(init_sig); ib=vm_src.find(".end method",ia)
if ia<0 or ib<0: raise SystemExit("MainViewModel constructor missing")
init=vm_src[ia:ib]
probe="invoke-interface {v1}, Ljava/util/List;->isEmpty()Z"
pi=init.find(probe)
if pi<0: raise SystemExit("Startup server-list empty check missing")
branch="    if-eqz v1, :cond_7"
bi=init.find(branch,pi)
if bi<0: raise SystemExit("Startup refresh gate changed")
replacement="""    if-nez v1, :welcome_refresh_first_launch_or_empty
    iget-object v1, v0, Lcom/vlessforu/vpn/ui/MainViewModel;->_isFirstLaunch:Lkotlinx/coroutines/flow/StateFlowImpl;
    invoke-virtual {v1}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/Boolean;
    invoke-virtual {v1}, Ljava/lang/Boolean;->booleanValue()Z
    move-result v1
    if-eqz v1, :cond_7
    :welcome_refresh_first_launch_or_empty"""
if "welcome_refresh_first_launch_or_empty" not in init:
    init=init[:bi]+replacement+init[bi+len(branch):]
vm_src=vm_src[:ia]+init+vm_src[ib:]
vm.write_text(vm_src,encoding="utf-8")
if "welcome_refresh_first_launch_or_empty" not in init or "->_isFirstLaunch" not in init:
    raise SystemExit("First-launch refresh gate was not installed")
if "SubscriptionStore;->builtin()Lcom/vlessforu/vpn/data/Subscription;" not in body:
    raise SystemExit("Welcome coroutine does not target canonical built-in subscription")
print("First-run welcome refresh now always requests the canonical built-in feed, even when other cached servers are already present.")
