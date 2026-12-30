#!/usr/bin/env python3
"""Stage 3F: assert reconnects retain the existing Android TUN descriptor."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
path = root / "smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
source = path.read_text(encoding="utf-8")

def method_body(signature: str) -> str:
    start = source.find(signature)
    if start < 0:
        raise SystemExit(f"ERROR: method not found: {signature}")
    end = source.find(".end method", start)
    if end < 0:
        raise SystemExit(f"ERROR: method terminator not found: {signature}")
    return source[start:end]

ensure = method_body(".method public final ensureTunnel(")
start_core = method_body(".method public final startCoreLocked(")
teardown = method_body(".method public final teardownLocked(")

required = [
    "->tun:Landroid/os/ParcelFileDescriptor;",
    "->hevRunning:Z",
    "TunSpec;->equals(Ljava/lang/Object;)Z",
    "Reusing existing TUN (server switch only)",
]
for token in required:
    if token not in ensure:
        raise SystemExit(f"ERROR: TUN reuse guard missing: {token}")
if ensure.find("Reusing existing TUN (server switch only)") > ensure.find("->buildTun("):
    raise SystemExit("ERROR: existing-TUN reuse path is not before buildTun")
if "->teardownLocked()V" in ensure:
    raise SystemExit("ERROR: ensureTunnel tears down the existing TUN")
if "->stopCoreLocked()V" not in start_core:
    raise SystemExit("ERROR: serialized core replacement guard missing")
if "->teardownLocked()V" in start_core:
    raise SystemExit("ERROR: core replacement unexpectedly tears down the TUN")
if "->stopHevLocked()V" not in teardown or "->stopCoreLocked()V" not in teardown:
    raise SystemExit("ERROR: explicit full teardown path changed unexpectedly")
if "->close()V" not in teardown:
    raise SystemExit("ERROR: explicit TUN close not found in teardown")
print("STAGE3F_TUN_CONTINUITY_STATIC_OK: same TunSpec + live HEV reuses existing TUN; core switch does not call teardown")
