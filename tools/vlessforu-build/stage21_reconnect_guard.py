#!/usr/bin/env python3
"""Stage 21: hold automatic wake-up retries while the physical network is offline.

This does not stop monitoring, clear retryPending, close the TUN, or alter
LIMITED / RESTRICTED_LTE behavior. The existing monitor can resume the pending
retry when Android reports that a physical network is available again.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]
if not dirs:
    raise SystemExit("No smali directories")

def find_one(rel):
    hits = [d / rel for d in dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f"Expected exactly one {rel}, found {len(hits)}")
    return hits[0]

def method(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("Missing method: " + signature)
    return a, b, src[a:b]

probe_path = find_one("com/vlessforu/vpn/net/NetworkProbe.smali")
probe = probe_path.read_text(encoding="utf-8")
offline_method = """.method public static isOffline()Z
    .locals 2
    sget-object v0, Lcom/vlessforu/vpn/net/NetworkProbe;->condition:Lkotlinx/coroutines/flow/ReadonlyStateFlow;
    invoke-virtual {v0}, Lkotlinx/coroutines/flow/ReadonlyStateFlow;->getValue()Ljava/lang/Object;
    move-result-object v0
    sget-object v1, Lcom/vlessforu/vpn/net/NetworkCondition;->OFFLINE:Lcom/vlessforu/vpn/net/NetworkCondition;
    if-ne v0, v1, :network_not_offline
    const/4 v0, 0x1
    return v0
    :network_not_offline
    const/4 v0, 0x0
    return v0
.end method
"""
if "isOffline()Z" not in probe:
    anchor = ".method public static get_whitelistMode()Lkotlinx/coroutines/flow/StateFlowImpl;"
    if probe.count(anchor) != 1:
        raise SystemExit("NetworkProbe insertion anchor changed")
    probe = probe.replace(anchor, offline_method + "\n" + anchor, 1)
elif offline_method not in probe:
    raise SystemExit("A different isOffline implementation already exists")
probe_path.write_text(probe, encoding="utf-8")

service_path = find_one("com/vlessforu/vpn/service/VlessForUVpnService.smali")
service = service_path.read_text(encoding="utf-8")
signature = ".method public final declared-synchronized wakeUp(Ljava/lang/String;)V"
a, b, body = method(service, signature)
call = "invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->isOffline()Z"
if call not in body:
    retry = "    iget-boolean v1, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->retryPending:Z"
    branch = "    if-eqz v1, :cond_6"
    if body.count(retry) != 1 or body.count(branch) != 1:
        raise SystemExit("wakeUp retryPending guard changed; refusing unsafe edit")
    pos = body.find(branch) + len(branch)
    gate = """
    invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->isOffline()Z
    move-result v3
    if-nez v3, :cond_6"""
    body = body[:pos] + gate + body[pos:]
    service = service[:a] + body + service[b:]
elif body.count(call) != 1:
    raise SystemExit("Unexpected duplicate offline guard in wakeUp")
service_path.write_text(service, encoding="utf-8")

# Fail-closed validation of the reconnect behavior and the already-working
# Stage 20 scan/TUN invariants. No mode or subscription code is rewritten here.
probe = probe_path.read_text(encoding="utf-8")
_, _, offline = method(probe, ".method public static isOffline()Z")
assert "NetworkCondition;->OFFLINE" in offline
service = service_path.read_text(encoding="utf-8")
_, _, wake = method(service, signature)
assert wake.count(call) == 1
assert "if-nez v3, :cond_6" in wake
assert "iput-boolean v2, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->retryPending:Z" in wake

_, _, ensure = method(service, ".method public final ensureTunnel(")
for token in ("->tun:Landroid/os/ParcelFileDescriptor;", "->hevRunning:Z",
              "TunSpec;->equals(Ljava/lang/Object;)Z",
              "Reusing existing TUN (server switch only)"):
    if token not in ensure:
        raise SystemExit("Existing TUN reuse invariant missing: " + token)
if "->teardownLocked()V" in ensure:
    raise SystemExit("ensureTunnel unexpectedly tears down the live TUN")
_, _, start_core = method(service, ".method public final startCoreLocked(")
if "->teardownLocked()V" in start_core:
    raise SystemExit("Core replacement unexpectedly tears down the TUN")

clinit_a, clinit_b, clinit = method(service, ".method static constructor <clinit>()V")
if "0x1388" not in clinit or "0x2710" not in clinit or "0x7530" in clinit or "0xea60" in clinit:
    raise SystemExit("Expected Stage 3 backoff 0/5/10 seconds was not preserved")

repo_path = find_one("com/vlessforu/vpn/data/ServerRepository.smali")
repo = repo_path.read_text(encoding="utf-8")
_, _, update_pings = method(repo, ".method public static updatePings(Ljava/util/Map;Z)V")
if update_pings.count("updatePingsAllSubscriptions(Ljava/util/Map;Z)V") > 1:
    raise SystemExit("Duplicate all-subscription ping fan-out detected")

main_path = find_one("com/vlessforu/vpn/ui/MainViewModel.smali")
main = main_path.read_text(encoding="utf-8")
_, _, scan = method(main, ".method public final testPingAll(Ljava/util/List;)V")
if "rebuildScanPool()V" not in scan:
    raise SystemExit("Stage 20 scan pool rebuild entry point missing")

print("STAGE21_RECONNECT_GUARD_OK: OFFLINE retries held without clearing retryPending; LIMITED/RESTRICTED_LTE unchanged; TUN reuse, 0/5/10 backoff and Stage 20 scan pool verified")
