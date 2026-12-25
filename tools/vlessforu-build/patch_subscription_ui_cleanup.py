#!/usr/bin/env python3
"""Remove global scan master switch and active-subscription radio from source rows."""
from pathlib import Path
import re
import sys

root=Path(sys.argv[1])
dirs=[d for d in root.glob("smali*") if d.is_dir()]
def find(rel):
    found=[d/rel for d in dirs if (d/rel).is_file()]
    if len(found)!=1: raise SystemExit(f"Expected one {rel}, found {found}")
    return found[0]
def region(src,signature):
    a=src.find(signature); b=src.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing method "+signature)
    return a,b,src[a:b]

server=find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src=server.read_text(encoding="utf-8")
sig=".method public static final SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
a,b,body=region(src,sig)
radio=re.compile(r"(?m)^\s*invoke-static(?:/range)? \{[^}]+\}, Landroidx/compose/material3/CardKt;->RadioButton\([^\n]+\)V\n")
body,n=radio.subn("",body)
if n!=1: raise SystemExit(f"Expected one source-row RadioButton, removed {n}")
if "RadioButton(" in body: raise SystemExit("RadioButton still present in SubscriptionRow")
server.write_text(src[:a]+body+src[b:],encoding="utf-8")
print("Removed active-source radio control.")

# Remove the master toggle call from the generated subscriptions-sheet composable.
sheet_candidates=[]
for d in dirs:
    for f in d.rglob("*.smali"):
        t=f.read_text(encoding="utf-8",errors="replace")
        if "ServerCardKt;->SubscriptionRow(" in t and "ModeBarKt;->NavigationRow(" in t:
            sheet_candidates.append(f)
if not sheet_candidates: raise SystemExit("Subscriptions sheet call-site not found")
sheet=sorted(sheet_candidates,key=lambda x:("SubscriptionsSheet" not in x.name,str(x)))[0]
t=sheet.read_text(encoding="utf-8")
t,n=re.subn(r"(?m)^\s*invoke-static(?:/range)? \{[^}]+\}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->show\(Landroidx/compose/runtime/GapComposer;\)V\s*\n?","",t)
if n!=1: raise SystemExit(f"Expected one master UI call, removed {n}")
t=t.replace('const-string v5, "Обновить все подписки"', 'const-string v5, "↻  ОБНОВИТЬ ВСЕ ПОДПИСКИ"')
t=t.replace('const-string v6, "Последовательно, без переключения активной подписки"', 'const-string v6, "Обновить все удалённые подписки"')
# NavigationRow is a full-width clickable row. Give its supporting label the
# primary color so the refresh action reads as an intentional action, not help text.
accent='''    const/4 v8, 0x0
    move-object v9, v12
    const/4 v10, 0x0
    const/4 v11, 0x0
    invoke-static/range {v5 .. v11}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow'''
accented='''    const/4 v8, 0x1
    move-object v9, v12
    const/4 v10, 0x0
    const/4 v11, 0x0
    invoke-static/range {v5 .. v11}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow'''
if t.count(accent) != 1:
    raise SystemExit("Refresh-all row call shape changed; refusing to alter another UI element")
t=t.replace(accent,accented,1)
if 'const-string v5, "↻  ОБНОВИТЬ ВСЕ ПОДПИСКИ"' not in t:
    raise SystemExit("Prominent refresh-all action title was not found")
if accented not in t:
    raise SystemExit("Primary-accent refresh-all action was not applied")
sheet.write_text(t,encoding="utf-8")
print("Refresh-all action styled as a prominent full-width clickable action.")

# Remove the all-sources aggregate toggle API from the persisted store.
store=find("com/vlessforu/vpn/data/SubscriptionScanStore.smali")
s=store.read_text(encoding="utf-8")
for method in ("areAllEnabled","setAllEnabled","toggleAll"):
    methods=list(re.finditer(r"(?m)^\.method[^\n]*",s))
    target=None
    for m in methods:
        if re.search(r"\b"+method+r"\(",m.group(0)):
            end=s.find(".end method",m.start())
            if end<0: raise SystemExit("Malformed store method "+method)
            target=(m.start(),end+len(".end method"))
            break
    if target is None: raise SystemExit("Master method missing: "+method)
    s=s[:target[0]]+s[target[1]:]
store.write_text(s,encoding="utf-8")
print("Removed obsolete global toggle methods.")

action=find("com/vlessforu/vpn/ui/SubscriptionScanToggleAction.smali")
s=action.read_text(encoding="utf-8")
s,n=re.subn(r"(?m)^\s*invoke-static \{\}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->refresh\(\)V\s*\n?","",s)
if n!=1: raise SystemExit(f"Expected one master refresh call in toggle action, removed {n}")
action.write_text(s,encoding="utf-8")
for rel in ("com/vlessforu/vpn/ui/SubscriptionScanMasterUi.smali","com/vlessforu/vpn/ui/SubscriptionScanMasterAction.smali"):
    for d in dirs:
        f=d/rel
        if f.exists(): f.unlink()

all_text="\n".join(f.read_text(encoding="utf-8",errors="replace") for d in dirs for f in d.rglob("*.smali"))
for token in ("SubscriptionScanMasterUi;","SubscriptionScanMasterAction;","->areAllEnabled()Z","->setAllEnabled(Z)V","->toggleAll()Z"):
    if token in all_text: raise SystemExit("Global master-toggle reference remains: "+token)
_,_,body=region(server.read_text(encoding="utf-8"),sig)
if "SubscriptionScanToggleUi;->showCompact" not in body: raise SystemExit("Per-subscription inline switch missing")
if "CardKt;->RadioButton(" in body: raise SystemExit("Active-source radio still present")

# Verify the refresh-all action is actually wired through the original callback,
# not merely rendered as a decorative row.
action=find("com/vlessforu/vpn/ui/RefreshAllSubscriptionsAction.smali").read_text(encoding="utf-8")
if 'const-string v1, "__refresh_all__"' not in action or "Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;" not in action:
    raise SystemExit("Refresh-all action callback is not wired")
if "RefreshAllSubscriptionsAction;-><init>" not in sheet.read_text(encoding="utf-8"):
    raise SystemExit("Refresh-all button does not create its callback")
selector_candidates=[p for d in dirs for p in d.rglob("MainViewModel*ExternalSyntheticLambda1.smali")]
if len(selector_candidates)!=1:
    raise SystemExit(f"Expected one subscription selection callback, found {selector_candidates}")
selector=selector_candidates[0].read_text(encoding="utf-8")
if 'const-string v7, "__refresh_all__"' not in selector or "MainViewModel;->refreshAllSubscriptions()V" not in selector:
    raise SystemExit("Refresh-all callback is not routed to the ViewModel")
coroutine=find("com/vlessforu/vpn/ui/RefreshAllSubscriptions.smali").read_text(encoding="utf-8")
if "ServerRepository;->getAllSourceSubscriptions()Ljava/util/List;" not in coroutine:
    raise SystemExit("Refresh-all no longer uses the complete source list")
if "ServerRepository;->refreshFromNetwork-BWLJW6A" not in coroutine:
    raise SystemExit("Refresh-all no longer uses the existing per-subscription refresh pipeline")
modebar=find("com/vlessforu/vpn/ui/components/ModeBarKt.smali").read_text(encoding="utf-8")
_,_,nav=region(modebar,".method public static final NavigationRow(")
if "clickable-oSLSa3U$default" not in nav:
    raise SystemExit("Refresh-all row is not backed by a clickable UI surface")
print("Verified: per-source switches only; refresh-all callback and original refresh pipeline are intact.")
