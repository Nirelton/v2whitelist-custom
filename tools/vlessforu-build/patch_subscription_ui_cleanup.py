#!/usr/bin/env python3
"""Remove global scan master switch and active-subscription radio from source rows."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
dirs = [d for d in root.glob("smali*") if d.is_dir()]
def find(rel):
    found=[d/rel for d in dirs if (d/rel).is_file()]
    if len(found)!=1: raise SystemExit(f"Expected one {rel}, found {found}")
    return found[0]
def region(src, signature):
    a=src.find(signature); b=src.find(".end method",a)
    if a<0 or b<0: raise SystemExit("Missing method "+signature)
    return a,b,src[a:b]

server=find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
src=server.read_text(encoding="utf-8")
sig=".method public static final SubscriptionRow(Lcom/vlessforu/vpn/data/Subscription;ZILkotlin/jvm/functions/Function0;Lkotlin/jvm/functions/Function0;ILkotlin/jvm/functions/Function0;Landroidx/compose/runtime/GapComposer;I)V"
a,b,body=region(src,sig)
radio=re.compile(r"(?m)^\s*invoke-static \{[^}]+\}, Landroidx/compose/material3/CardKt;->RadioButton\([^\n]+\)\n")
body,n=radio.subn("",body)
if n!=1: raise SystemExit(f"Expected one source-row RadioButton, removed {n}")
if "RadioButton(" in body: raise SystemExit("RadioButton still present in SubscriptionRow")
server.write_text(src[:a]+body+src[b:],encoding="utf-8")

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
t,n=re.subn(r"(?m)^\s*invoke-static \{v12\}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->show\(Landroidx/compose/runtime/GapComposer;\)V\s*\n?","",t)
if n!=1:
    # Search for a register variation, but only remove this exact helper call.
    t,n2=re.subn(r"(?m)^\s*invoke-static \{[^}]+\}, Lcom/vlessforu/vpn/ui/SubscriptionScanMasterUi;->show\(Landroidx/compose/runtime/GapComposer;\)V\s*\n?","",t)
    n+=n2
if n!=1: raise SystemExit(f"Expected one master UI call, removed {n}")
sheet.write_text(t,encoding="utf-8")

# Remove global switch implementation classes and the obsolete aggregate state methods.
store=find("com/vlessforu/vpn/data/SubscriptionScanStore.smali")
s=store.read_text(encoding="utf-8")
for method in ("areAllEnabled","setAllEnabled","toggleAll"):
    m=re.search(r"(?ms)^\.method public static "+method+r"\([^\n]*\n.*?^\.end method\s*\n?",s)
    if not m: raise SystemExit("Master method missing: "+method)
    s=s[:m.start()]+s[m.end():]
store.write_text(s,encoding="utf-8")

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

# Final static checks.
src=server.read_text(encoding="utf-8")
_,_,body=region(src,sig)
if "SubscriptionScanToggleUi;->showCompact" not in body: raise SystemExit("Per-subscription inline switch missing")
if "CardKt;->RadioButton(" in body: raise SystemExit("Source radio circle remains")
print("Per-subscription switches retained; global master switch and source-selection radio removed.")
