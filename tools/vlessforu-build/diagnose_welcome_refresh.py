#!/usr/bin/env python3
from pathlib import Path
import re,sys
root=Path(sys.argv[1])
for d in root.glob("smali*"):
  for p in d.rglob("*.smali"):
    s=p.read_text(encoding="utf-8",errors="replace")
    if "refreshSubscription" in s or "_welcomeSubUpdated" in s or "_welcomeUpdateError" in s:
      print("\n### WELCOME-REFRESH-DIAG",p)
      for m in re.finditer(r"(?m)^\.method[^\n]*",s):
        a=m.start(); b=s.find(".end method",a)
        if b<0: continue
        body=s[a:b]
        if "refreshSubscription" in body or "_welcomeSubUpdated" in body or "_welcomeUpdateError" in body:
          print(body+".end method")
