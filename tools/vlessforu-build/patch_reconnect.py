#!/usr/bin/env python3
"""Reset stale TUN/core state during automatic failover; never auto-restart an active WARP tunnel."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"
service = smali / "com/vlessforu/vpn/service/VlessForUVpnService.smali"
source = service.read_text(encoding="utf-8")

# Update the actual wakeUp call, not an unrelated 0xc constant in the method.
sig = ".method public final wakeUp(Ljava/lang/String;)V"
a = source.find(sig)
b = source.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("wakeUp method not found")
body = source[a:b]
call = "invoke-static {p0, v2, v2, p1, v0}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default"
call_at = body.find(call)
if call_at < 0:
    raise SystemExit("wakeUp retry callsite changed")
const_at = body.rfind("const/16 v0, 0xc", 0, call_at)
if const_at >= 0:
    body = body[:const_at] + body[const_at:].replace("const/16 v0, 0xc", "const/16 v0, 0xe", 1)
    source = source[:a] + body + source[b:]
    service.write_text(source, encoding="utf-8")
    print("Wake-up retry clears stale candidate failures")

# Reset only the tunnel engine/TUN descriptor; keep Android's VpnService alive.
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

# Locate the exact failover coroutine even if Apktool places it in another smali dex.
probe = smali / "com/vlessforu/vpn/net/NetworkProbe$observe$2.smali"
if not probe.exists():
    matches = list(root.glob("smali*/com/vlessforu/vpn/net/NetworkProbe$observe$2.smali"))
    if not matches:
        raise SystemExit("NetworkProbe failover coroutine not found")
    probe = matches[0]
s = probe.read_text(encoding="utf-8")
if "AutoRecovery;->prepare" not in s:
    call = "invoke-static {v0, v6, v6, v4, v2}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default"
    if s.count(call) != 1:
        raise SystemExit("Automatic failover callsite changed; refusing unsafe recovery patch")
    call_at = s.find(call)
    const_at = s.rfind("const/16 v2, 0xc", 0, call_at)
    if const_at < 0:
        raise SystemExit("Automatic failover retry flag not found")
    replacement = """    move-object/from16 v1, p0
    iget-object v1, v1, Lcom/vlessforu/vpn/net/NetworkProbe$observe$2;->L$5:Ljava/lang/Object;
    check-cast v1, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v0, v1}, Lcom/vlessforu/vpn/service/AutoRecovery;->prepare(Lcom/vlessforu/vpn/service/VlessForUVpnService;Lcom/vlessforu/vpn/core/ServerProfile;)Ljava/lang/String;
    move-result-object v5
    if-eqz v5, :auto_reconnect_after_reset
    goto/16 :goto_4
    :auto_reconnect_after_reset
    const/16 v2, 0xe
    const/4 v4, 0x0
    invoke-static {v0, v5, v6, v4, v2}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default(Lcom/vlessforu/vpn/service/VlessForUVpnService;Ljava/lang/String;Lcom/vlessforu/vpn/core/ConnectionMode;ZI)V"""
    call_end = s.find("\n", call_at)
    if call_end < 0:
        raise SystemExit("Automatic failover call line is unterminated")
    s = s[:const_at] + replacement + s[call_end + 1:]
    probe.write_text(s, encoding="utf-8")
    print("Automatic failover resets stale TUN/core state; WARP mode pins the selected profile")
else:
    print("Automatic recovery patch already present")

if "AutoRecovery;->prepare" not in probe.read_text(encoding="utf-8"):
    raise SystemExit("Automatic recovery validation failed")
