#!/usr/bin/env python3
"""Stage 2D: reserve fresh local registers for the legacy Yandex route.

The Stage 2C route used v14-v17 directly. If any of those registers overlap
live coroutine/exception temporaries in the 2.2.0 method, ART can reject the
class before Application.onCreate completes. This patch allocates four locals
above the method's existing local-register range and rewrites only the injected
route block. All original register indices and p-register aliases stay intact.
"""
from pathlib import Path
import re
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
script = Path(__file__).resolve().parents[1] / "vlessforu-build" / "patch_yandex.py"
subprocess.run([sys.executable, str(script), str(root)], check=True)

path = root / "smali/com/vlessforu/vpn/data/ServerRepository.smali"
text = path.read_text(encoding="utf-8")
start = text.find(".method public final refreshFromNetwork-yxL6bBk(")
end = text.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ERROR: refreshFromNetwork method anchor missing")
method = text[start:end]
locals_match = re.search(r"(?m)^(\s*)\.locals\s+(\d+)\s*$", method)
if not locals_match:
    raise SystemExit("ERROR: expected .locals declaration; refusing to guess register layout")
base = int(locals_match.group(2))
marker = "    # Append only after the normal tunnel/direct ordering is finalized.\n"
block_start = method.find(marker)
block_end_marker = "    move-object v4, v14\n"
block_end = method.find(block_end_marker, block_start)
if block_start < 0 or block_end < 0:
    raise SystemExit("ERROR: Stage 2C route block anchors missing or ambiguous")
block_end += len(block_end_marker)
block = method[block_start:block_end]
for old in range(14, 18):
    if f"v{old}" not in block:
        raise SystemExit(f"ERROR: expected v{old} in injected route block")
for old, new in zip(range(14, 18), range(base, base + 4)):
    block = re.sub(rf"\bv{old}\b", f"v{new}", block)
method = method[:block_start] + block + method[block_end:]
method = re.sub(r"(?m)^(\s*)\.locals\s+\d+\s*$",
                lambda m: f"{m.group(1)}.locals {base + 4}", method, count=1)
text = text[:start] + method + text[end:]
path.write_text(text, encoding="utf-8")

# Verify the method now has four additional local registers. The injected
# instructions intentionally use v14-v17 after the .locals expansion: these
# are now newly allocated locals, while p-register aliases continue to refer
# to the original parameters at their shifted physical indices.
method = text[start:text.find(".end method", start)]
updated_locals = re.search(r"(?m)^\s*\.locals\s+(\d+)\s*$", method)
if not updated_locals or int(updated_locals.group(1)) != base + 4:
    raise SystemExit("ERROR: method local-register window was not expanded by four")
expected_tail = f"    move-object v4, v{base}\n"
if expected_tail not in method:
    raise SystemExit("ERROR: final route-list assignment does not use reserved local register")
print(f"STAGE2D_REGISTER_ISOLATION_OK old_locals={base} new_locals={base + 4}")

# CI trigger marker: validate Stage 2D after register-check correction.
