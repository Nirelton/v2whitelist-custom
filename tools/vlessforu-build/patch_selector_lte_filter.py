#!/usr/bin/env python3
"""Keep all eligible servers in whitelist and blacklist; LTE is no longer an exclusive pool filter."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
matches=[p for d in root.glob("smali*") for p in d.rglob("ServerSelector.smali")]
if len(matches)!=1: raise SystemExit(f"Expected one ServerSelector.smali, found {matches}")
p=matches[0]
src=p.read_text(encoding="utf-8")
sig=".method public static eligible$default(Lcom/vlessforu/vpn/servers/ServerSelector;Ljava/util/List;ZLjava/util/Set;Lkotlin/jvm/functions/Function1;I)Ljava/util/ArrayList;"
a=src.find(sig); b=src.find(".end method",a)
if a<0 or b<0: raise SystemExit("ServerSelector.eligible$default not found")
body=src[a:b]
start=body.find("    :goto_4\n")
end=body.find("    :goto_7\n",start+1)
if start<0 or end<0: raise SystemExit("Whitelist/blacklist LTE candidate filter labels not found")
block=body[start:end]
if "if-eqz p2, :cond_b" not in block or block.count("->isLte()Z")!=2:
    raise SystemExit("Unexpected LTE filter layout; refusing unsafe patch")
label_end=end+len("    :goto_7\n")
body=body[:start]+"    :goto_4\n\n    :goto_7\n"+body[label_end:]
if body.count("->isLte()Z")!=1: raise SystemExit("Separate region LTE rule was unexpectedly altered")
if "if-eqz p2, :cond_b" in body: raise SystemExit("Mode-specific LTE pool filter survived")
src=src[:a]+body+src[b:]
p.write_text(src,encoding="utf-8")
print("Whitelist/blacklist candidate pools now retain all otherwise eligible profiles; LTE is no longer an exclusive filter.")
