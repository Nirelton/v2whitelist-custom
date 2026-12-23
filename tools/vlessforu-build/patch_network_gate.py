#!/usr/bin/env python3
"""Avoid bypassing reconnect backoff while Android reports no network at all.

Network recovery policy is being audited separately; do not broaden OFFLINE to
LIMITED/RESTRICTED_LTE without validating the probe and resume callback path.
"""
from pathlib import Path
import sys

smali = Path(sys.argv[1]) / "smali"

def get(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def put(p, s):
    p.write_text(s, encoding="utf-8")

p, s = get("com/vlessforu/vpn/net/NetworkProbe.smali")
if "isOffline()Z" not in s:
    anchor = ".method public static get_whitelistMode()Lkotlinx/coroutines/flow/StateFlowImpl;"
    method = """.method public static isOffline()Z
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
    if anchor not in s:
        raise SystemExit("NetworkProbe insertion anchor changed")
    put(p, s.replace(anchor, method + anchor, 1))

p, s = get("com/vlessforu/vpn/service/VlessForUVpnService.smali")
if "NetworkProbe;->isOffline()Z" not in s:
    anchor = """    iget-boolean v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->retryPending:Z

    .line 59
    .line 60
    if-eqz v0, :cond_5

    .line 61"""
    inject = """    iget-boolean v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->retryPending:Z

    .line 59
    .line 60
    if-eqz v0, :cond_5
    invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->isOffline()Z
    move-result v0
    if-nez v0, :cond_5

    .line 61"""
    if anchor not in s:
        raise SystemExit("wakeUp retry gate anchor changed")
    put(p, s.replace(anchor, inject, 1))

print("Reconnect wake-up now respects OFFLINE; LIMITED and RESTRICTED_LTE still reconnect.")
