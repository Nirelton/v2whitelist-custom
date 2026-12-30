#!/usr/bin/env python3
"""Stage 4A: expand the existing warm-start candidate shortlist from 2 to 4."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
path = root / "smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
if not path.is_file():
    raise SystemExit("ERROR: VlessForUVpnService.smali missing")

source = path.read_text(encoding="utf-8")
signature = ".method public static warmCandidates(Ljava/util/ArrayList;)Ljava/util/List;"
start = source.find(signature)
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ERROR: exact warmCandidates method not found")
body = source[start:end]

old = (
    "    const/4 p0, 0x2\n\n"
    "    .line 222\n"
    "    invoke-static {p0, v2}, Lkotlin/collections/CollectionsKt;->take(ILjava/util/List;)Ljava/util/List;"
)
new = old.replace("const/4 p0, 0x2", "const/4 p0, 0x4", 1)

if body.count(old) == 1:
    body = body.replace(old, new, 1)
elif body.count(new) == 1 and old not in body:
    print("Stage 4A warm candidate cap already set to 4")
else:
    raise SystemExit(
        "ERROR: expected exactly one original warmCandidates take(2) anchor; "
        f"old={body.count(old)} new={body.count(new)}"
    )

source = source[:start] + body + source[end:]
path.write_text(source, encoding="utf-8")

check = path.read_text(encoding="utf-8")
start = check.find(signature)
end = check.find(".end method", start)
body = check[start:end]
if body.count(new) != 1 or old in body:
    raise SystemExit("ERROR: warm candidate cap postflight failed")
if "ServerRace;->eligible$default" not in check and "warmCandidates" not in body:
    raise SystemExit("ERROR: unexpected candidate selection structure")

print("STAGE4A_WARM_PRIORITY_OK candidates=2->4; remaining scan pool and probe deadlines unchanged")
