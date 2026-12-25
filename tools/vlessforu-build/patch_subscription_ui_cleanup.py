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
t=t.replace('const-string v6, "Последовательно, без переключения активной подписки"', 'const-string v6, "Нажмите — обновятся все источники по очереди"')
if 'const-string v5, "↻  ОБНОВИТЬ ВСЕ ПОДПИСКИ"' not in t:
    raise SystemExit("Prominent refresh-all action title was not found")
sheet.write_text(t,encoding="utf-8")
print("Removed global master switch from subscriptions sheet.")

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
print("Verified: only per-source switches remain; no global switch or active-source radio.")
