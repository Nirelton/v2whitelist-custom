#!/usr/bin/env python3
"""Stage 20: keep subscription-aware LTE policy from being reapplied globally.

Stage 19 filters LTE profiles only inside the builtin subscription. The stock
ServerRace.eligible() then applied a second LTE/region filter to the merged
pool, unintentionally dropping ordinary enabled subscriptions. Skip those two
global filters: source enablement/BLACK-WHITE and builtin LTE rules have
already been applied while constructing the shared pool.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

hits = [d / "com/vlessforu/vpn/servers/ServerRace.smali"
        for d in dirs if (d / "com/vlessforu/vpn/servers/ServerRace.smali").is_file()]
if len(hits) != 1:
    raise SystemExit(f"Expected one ServerRace.smali, found {hits}")

path = hits[0]
src = path.read_text(encoding="utf-8")
sig = ".method public static eligible$default(Lcom/vlessforu/vpn/servers/ServerRace;Ljava/util/List;ZLjava/util/Set;Lkotlin/jvm/functions/Function1;Lkotlin/jvm/functions/Function1;ZI)Ljava/util/ArrayList;"
a = src.find(sig)
b = src.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ServerRace.eligible$default not found")
body = src[a:b]

# Skip non-Russia's global non-LTE-only filtering of every subscription source.
region_gate = "    if-eqz v4, :cond_8"
# Skip whitelist's global LTE-only filtering of every subscription source.
whitelist_gate = "    if-eqz p2, :cond_f"

if body.count(region_gate) != 1:
    raise SystemExit("Unexpected region LTE gate layout")
if body.count(whitelist_gate) != 1:
    raise SystemExit("Unexpected whitelist LTE gate layout")
if "    :goto_7" not in body or "    :goto_a" not in body:
    raise SystemExit("Expected safe join labels are missing")

body = body.replace(region_gate, "    goto :goto_7", 1)
body = body.replace(whitelist_gate, "    goto :goto_a", 1)

if region_gate in body or whitelist_gate in body:
    raise SystemExit("A global LTE gate remains")
if body.count("goto :goto_7") < 1 or body.count("goto :goto_a") < 1:
    raise SystemExit("LTE bypass jumps were not written")

src = src[:a] + body + src[b:]
path.write_text(src, encoding="utf-8")

report = root.parent / "STAGE20_SERVER_RACE_SELECTOR.txt"
report.write_text(
    "STAGE20_OK: removed global LTE/region filtering from merged ServerRace pool; "
    "builtin-only LTE whitelist policy remains in BuiltinScanFilter; "
    "normal enabled subscription profiles are no longer discarded by global LTE rules\n",
    encoding="utf-8",
)
print(report.read_text(encoding="utf-8").strip())
