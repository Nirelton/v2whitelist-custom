#!/usr/bin/env python3
"""Keep all eligible servers in whitelist and blacklist; LTE is no longer an exclusive pool filter."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
matches = [p for d in root.glob("smali*") for p in d.rglob("ServerSelector.smali")]
if len(matches) != 1:
    raise SystemExit(f"Expected one ServerSelector.smali, found {matches}")
p = matches[0]
src = p.read_text(encoding="utf-8")
sig = ".method public static eligible$default(Lcom/vlessforu/vpn/servers/ServerSelector;Ljava/util/List;ZLjava/util/Set;Lkotlin/jvm/functions/Function1;I)Ljava/util/ArrayList;"
a = src.find(sig)
b = src.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ServerSelector.eligible$default not found")
body = src[a:b]
pattern = re.compile(r"(?ms)^    :goto_4\s*\n(?P<block>.*?)(?=^    :goto_7\s*\n    new-instance v3, Ljava/util/ArrayList;)")
m = pattern.search(body)
if not m:
    raise SystemExit("Whitelist/blacklist LTE candidate filter block not found")
block = m.group("block")
if "if-eqz p2, :cond_b" not in block or block.count("->isLte()Z") != 2:
    raise SystemExit("Unexpected LTE filter layout; refusing unsafe patch")
body = body[:m.start()] + "    :goto_4\n\n" + body[m.end():]
if body.count("->isLte()Z") != 1:
    raise SystemExit("Expected to retain only the separate non-Russia region LTE policy")
if "if-eqz p2, :cond_b" in body:
    raise SystemExit("Whitelist/blacklist mode-specific candidate gate survived")
src = src[:a] + body + src[b:]
p.write_text(src, encoding="utf-8")
print("Whitelist/blacklist selector no longer drops non-preferred LTE class; all remaining eligible sources stay in the candidate pool.")
