#!/usr/bin/env python3
"""Refresh the retry candidate set during automatic recovery without stopping the VPN service."""
from pathlib import Path
import sys

target = Path(sys.argv[1]) / "smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
source = target.read_text(encoding="utf-8")
signature = ".method public final wakeUp(Ljava/lang/String;)V"
start = source.find(signature)
if start < 0:
    raise SystemExit("wakeUp method not found")
end = source.find(".end method", start)
if end < 0:
    raise SystemExit("wakeUp terminator not found")
body = source[start:end]
old = "    const/16 v0, 0xc\n\n    .line 89\n    .line 90\n    invoke-static {p0, v2, v2, p1, v0}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default(Lcom/vlessforu/vpn/service/VlessForUVpnService;Ljava/lang/String;Lcom/vlessforu/vpn/core/ConnectionMode;ZI)V"
new = "    const/16 v0, 0xe\n\n    .line 89\n    .line 90\n    invoke-static {p0, v2, v2, p1, v0}, Lcom/vlessforu/vpn/service/VlessForUVpnService;->connect$default(Lcom/vlessforu/vpn/service/VlessForUVpnService;Ljava/lang/String;Lcom/vlessforu/vpn/core/ConnectionMode;ZI)V"
if new in body:
    print("Recovery retry already updated")
elif old in body:
    body = body.replace(old, new, 1)
    target.write_text(source[:start] + body + source[end:], encoding="utf-8")
    print("Automatic retry now clears stale candidate failures while keeping the VPN service alive")
else:
    raise SystemExit("Retry callsite changed; patch not applied")
