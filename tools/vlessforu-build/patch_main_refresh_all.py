#!/usr/bin/env python3
"""Route the main screen quick refresh action through the all-source updater."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
matches=[p for d in root.glob("smali*") for p in d.rglob("MainActivityKt$$ExternalSyntheticLambda25.smali")]
if len(matches)!=1:
    raise SystemExit(f"Expected one MainActivity refresh callback, found {matches}")
p=matches[0]
src=p.read_text(encoding="utf-8")
sig=".method public final invoke()Ljava/lang/Object;"
a=src.find(sig); b=src.find(".end method",a)
if a<0 or b<0: raise SystemExit("Main screen refresh callback method missing")
body=src[a:b]
old="""    const/4 v0, 0x0

    .line 16
    const/4 v1, 0x3

    .line 17
    invoke-static {p0, v0, v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->refreshSubscription$default(Lcom/vlessforu/vpn/ui/MainViewModel;Lkotlin/jvm/functions/Function1;I)V"""
new="""    invoke-virtual {p0}, Lcom/vlessforu/vpn/ui/MainViewModel;->refreshAllSubscriptions()V"""
if body.count(old)!=1: raise SystemExit("Expected exactly one active-only quick refresh callback")
body=body.replace(old,new,1)
if "refreshSubscription$default" in body: raise SystemExit("Active-only quick refresh path remains")
if "refreshAllSubscriptions()V" not in body: raise SystemExit("All-source quick refresh call missing")
p.write_text(src[:a]+body+src[b:],encoding="utf-8")
print("Main-screen quick refresh now invokes refreshAllSubscriptions().")
