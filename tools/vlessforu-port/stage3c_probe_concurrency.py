#!/usr/bin/env python3
"""Stage 3C: modestly increase concurrent native DNS/Google probes from 6 to 8."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()
path = root / "smali/com/vlessforu/vpn/servers/ServerTester.smali"
source = path.read_text(encoding="utf-8")

start = source.find(".method static constructor <clinit>()V")
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ERROR: ServerTester <clinit> not found")
method = source[start:end]

pattern = re.compile(
    r"(new-instance v(?P<reg>\\d+), Lkotlinx/coroutines/sync/SemaphoreImpl;\\n"
    r"(?:.*\\n){0,6}?    const/4 v(?P=reg), )0x6(\\n"
    r"    invoke-direct \\{v(?P=reg), v(?P=reg)\\}, "
    r"Lkotlinx/coroutines/sync/SemaphoreAndMutexImpl;-><init>\\(I\\)V)"
)
matches = list(pattern.finditer(method))
if len(matches) != 1:
    raise SystemExit(f"ERROR: expected one six-permit native probe semaphore, found {len(matches)}")

method = pattern.sub(r"\\g<1>0x8\\g<3>", method, count=1)
source = source[:start] + method + source[end:]
path.write_text(source, encoding="utf-8")

check = path.read_text(encoding="utf-8")
if "new-instance v0, Lkotlinx/coroutines/sync/SemaphoreImpl;" not in method:
    raise SystemExit("ERROR: semaphore construction missing")
if "const/4 v1, 0x8" not in method or "const/4 v1, 0x6" in method:
    raise SystemExit("ERROR: semaphore permit count did not become exactly 8")
if "ServerTester;->nativePermits:Lkotlinx/coroutines/sync/SemaphoreImpl;" not in check:
    raise SystemExit("ERROR: nativePermits field missing")
print("STAGE3C_PROBE_CONCURRENCY_OK permits=6->8; DNS/Google probe semaphore only")
