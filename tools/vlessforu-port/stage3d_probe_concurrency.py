#!/usr/bin/env python3
"""Stage 3D: one-step increase of native DNS/Google probe concurrency (8 -> 9)."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
path = root / "smali/com/vlessforu/vpn/servers/ServerTester.smali"
source = path.read_text(encoding="utf-8")
start = source.find(".method static constructor <clinit>()V")
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ERROR: ServerTester <clinit> not found")
method = source[start:end]

old = (
    "    new-instance v0, Lkotlinx/coroutines/sync/SemaphoreImpl;\n\n"
    "    .line 9\n"
    "    .line 10\n"
    "    const/16 v1, 0x8\n\n"
    "    .line 11\n"
    "    invoke-direct {v0, v1}, Lkotlinx/coroutines/sync/SemaphoreAndMutexImpl;-><init>(I)V"
)
new = old.replace("const/16 v1, 0x8", "const/16 v1, 0x9")
if method.count(old) != 1:
    raise SystemExit(f"ERROR: expected one exact eight-permit semaphore initializer, found {method.count(old)}")
method = method.replace(old, new, 1)
source = source[:start] + method + source[end:]
path.write_text(source, encoding="utf-8")

check = path.read_text(encoding="utf-8")
if new not in check or old in check:
    raise SystemExit("ERROR: semaphore permit count did not become exactly 9")
if "ServerTester;->nativePermits:Lkotlinx/coroutines/sync/SemaphoreImpl;" not in check:
    raise SystemExit("ERROR: nativePermits field missing")
print("STAGE3D_PROBE_CONCURRENCY_OK permits=8->9; DNS/Google probe semaphore only")
