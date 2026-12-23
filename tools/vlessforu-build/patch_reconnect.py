#!/usr/bin/env python3
"""Reset stale TUN/core state during automatic failover; pin WARP while WARP mode is active."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
smali = root / "smali"
service = smali / "com/vlessforu/vpn/service/VlessForUVpnService.smali"
source = service.read_text(encoding="utf-8")

# A user-initiated retry and a watchdog retry must both clear stale failed-node state.
sig = ".method public final wakeUp(Ljava/lang/String;)V"
a = source.find(sig)
b = source.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("wakeUp method not found")
body = source[a:b]
old = "const/16 v0, 0xc"
new = "const/16 v0, 0xe"
if new not in body:
    if old not in body:
        raise SystemExit("wakeUp retry flags changed")
    body = body.replace(old, new, 1)
    source = source[:a] + body + source[b:]
    service.write_text(source, encoding="utf-8")
    print("Wake-up retry clears stale candidate failures")

# Automatic failover recovery is a local TUN/core reset, not a VpnService stopSelf().
helper = smali / "com/vlessforu/vpn/service/AutoRecovery.smali"
helper.parent.mkdir(parents=True, exist_ok=True)
helper.write_text(r""".class public final Lcom/vlessforu/vpn/service/AutoRecovery;
.super Ljava/lang/Object;
.method public static prepare(Lcom/vlessforu/vpn/service/VlessForUVpnService;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
 .locals 3
 if-eqz p1, :reset_tunnel
 invoke-static {p1}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
 move-result v0
 if-eqz v0, :reset_tunnel
 invoke-static {}, Lcom/vlessforu/vpn/data/WarpMode;->isEnabled()Z
 move-result v0
 if-eqz v0, :reset_tunnel
 invoke-virtual {p1}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
 move-result-object v0
 return-object v0
 :reset_tunnel
 iget-object v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->tunnelLock:Ljava/lang/Object;
 monitor-enter v0
 :try_start_0
 invoke-virtual {p0}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->teardownLocked()V
 :try_end_0
 .catchall {:try_start_0 .. :try_end_0} :catchall_0
 monitor-exit v0
 const/4 v1, 0x0
 return-object v1
 :catchall_0
 move-exception v1
 monitor-exit v0
 throw v1
.end method
""", encoding="utf-8")

# Locate the exact failover coroutine even if Apktool puts it in another smali dex.
probe = smali / "com/vlessforu/vpn/net/NetworkProbe$observe$2.smali"
if not probe.exists():
    matches = list(root.glob("smali*/com/vlessforu/vpn/net/NetworkProbe$observe$2.smali"))
    if not matches:
        raise SystemExit("NetworkProbe failover coroutine not found")
    probe = matches[0]
s = probe.read_text(encoding="utf-8")
if "AutoRecovery;->prepare" not in s:
    pattern = re.compile(
        r"    const/16 v2, 0xc\n"
        r"(?:[ \t]*\.line \d+\n)*"
        r"    const/4 v4, 0x0\n"
        r"(?:[ \t]*\.line \d+\n)*"
        r"    invoke-static \{v0, v6, v6, v4, v2\}, "
        r"Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect\$default"
        r"\(Lcom/vlessforu/vpn/service/VlessForUVpnService;Ljava/lang/String;"
        r"Lcom/vlessforu/vpn/core/ConnectionMode;ZI\)V"
    )
    replacement = """    iget-object v1, p0, Lcom/vlessforu/vpn/net/NetworkProbe$observe$2;->L$5:Ljava/lang/Object;
    check-cast v1, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/service/AutoRecovery;->prepare(Lcom/vlessforu/vpn/service/VlessForUVpnService;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v6
    const/16 v2, 0xe
    const/4 v4, 0x0
    invoke-static {v0, v6, v6, v4, v2}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default(Lcom/vlessforu/vpn/service/VlessForUVpnService;Ljava/lang/String;Lcom/vlessforu/vpn/core/ConnectionMode;ZI)V"""
    s, count = pattern.subn(replacement, s, count=1)
    if count != 1:
        raise SystemExit("Automatic failover callsite changed; refusing unsafe recovery patch")
    probe.write_text(s, encoding="utf-8")
    print("Automatic failover now resets stale TUN/core state; WARP mode retries the selected profile")
else:
    print("Automatic recovery patch already present")

if "AutoRecovery;->prepare" not in probe.read_text(encoding="utf-8"):
    raise SystemExit("Automatic recovery validation failed")
