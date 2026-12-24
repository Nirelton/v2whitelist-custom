#!/usr/bin/env python3
"""Remove disruptive hard-reset recovery and keep scan result fan-out single-shot."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    matches = [p for d in root.glob("smali*") if (p := d / rel).exists()]
    if len(matches) != 1:
        raise SystemExit("Expected exactly one smali for " + rel + "; found " + str(len(matches)))
    p = matches[0]
    return p, p.read_text(encoding="utf-8")

def write(p, s):
    p.write_text(s, encoding="utf-8")

# A retry must not tear down the live TUN. The previous patch forced a full
# core/TUN teardown after three wakeUp calls, making the Android VPN indicator
# disappear during otherwise recoverable reconnects.
p, s = read("com/vlessforu/vpn/service/VlessForUVpnService.smali")
field = ".field public volatile autoRecoveryCount:I"
if field in s:
    s = s.replace(field, "", 1)

sig = ".method public final wakeUp(Ljava/lang/String;)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("wakeUp method not found")
body = s[a:b]
start = body.find("    iget v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I")
if start >= 0:
    end_marker = "    :auto_recovery_reset_done"
    end = body.find(end_marker, start)
    if end < 0:
        raise SystemExit("auto recovery teardown block is incomplete")
    end += len(end_marker)
    body = body[:start] + body[end:]
    s = s[:a] + body + s[b:]

sig = ".method public final onConnected(Lcom/vlessforu/vpn/core/TunnelPlan;Z)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("onConnected method not found")
body = s[a:b]
reset = "    const/4 v0, 0x0\n    iput v0, p0, Lcom/vlessforu/vpn/service/VlessForUVpnService;->autoRecoveryCount:I\n\n"
body = body.replace(reset, "")
s = s[:a] + body + s[b:]
if "autoRecoveryCount:I" in s or "auto_recovery_reset_done" in s:
    raise SystemExit("Disruptive auto-recovery teardown remains")
write(p, s)

# Scanner flush already fans out the aggregate ping map to every source
# subscription. Remove the second fan-out that patch_scan_all injected into
# updatePings itself; this avoids duplicate writes/races on every flush.
p, s = read("com/vlessforu/vpn/data/ServerRepository.smali")
sig = ".method public static updatePings(Ljava/util/Map;Z)V"
a = s.find(sig)
b = s.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("updatePings method not found")
body = s[a:b]
duplicate = """    :cond_4
    if-eqz p1, :skip_scan_all_persist
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-eqz v0, :skip_scan_all_persist
    invoke-static/range {p0 .. p0}, Lcom/vlessforu/vpn/data/ServerRepository;->updatePingsAllSubscriptions(Ljava/util/Map;)V
    :skip_scan_all_persist
    monitor-exit v1"""
if duplicate in body:
    body = body.replace(duplicate, "    :cond_4\n    monitor-exit v1", 1)
elif "updatePingsAllSubscriptions(Ljava/util/Map;)V" in body:
    raise SystemExit("Unexpected duplicate scan fan-out shape; refusing unsafe edit")
s = s[:a] + body + s[b:]
if "updatePingsAllSubscriptions(Ljava/util/Map;)V" in body:
    raise SystemExit("Duplicate scan fan-out remains in updatePings")
write(p, s)

# Fail-closed validation: the only all-subscription fan-out is the scanner's
# flush, and no retry path performs a hard tunnel teardown.
p, scan = read("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali")
flush_sig = ".method public static final invokeSuspend$flush(Ljava/util/concurrent/ConcurrentHashMap;)V"
fa = scan.find(flush_sig)
fb = scan.find(".end method", fa)
if fa < 0 or fb < 0 or "updatePingsAllSubscriptions(Ljava/util/Map;)V" not in scan[fa:fb]:
    raise SystemExit("Single scan flush fan-out missing")
if scan.count("updatePingsAllSubscriptions(Ljava/util/Map;)V") != 1:
    raise SystemExit("Expected exactly one scan flush fan-out call")

# Emit the exact country-filter resources and their smali call sites for audit.
import xml.etree.ElementTree as ET
for strings_file in (root / "res").glob("values*/strings.xml"):
    try:
        tree = ET.parse(strings_file)
    except Exception:
        continue
    for node in tree.getroot().findall("string"):
        value = "".join(node.itertext())
        if "стра" in value.lower() or "countr" in value.lower():
            name = node.attrib.get("name", "")
            print("COUNTRY_RESOURCE", strings_file, name, value[:180])
            token = "R$string;->" + name + ":I"
            for smali_file in root.glob("smali*/**/*.smali"):
                try:
                    data = smali_file.read_text(encoding="utf-8")
                except Exception:
                    continue
                if token in data:
                    print("COUNTRY_CALLSITE", smali_file, token)


for dex_dir in root.glob("smali*"):
    for smali_file in dex_dir.rglob("*.smali"):
        try:
            lines = smali_file.read_text(encoding="utf-8").splitlines()
        except Exception:
            continue
        for i, line in enumerate(lines):
            low = line.lower()
            if "все страны" in low or "all countries" in low or "countryfilter" in low or "country_filter" in low:
                method = next((lines[j].strip() for j in range(i, -1, -1) if lines[j].startswith(".method ")), "<no method>")
                print("COUNTRY_SMALI", smali_file, method, line.strip())


# Automatic failover must not destroy the live Android VPN interface before connect() owns the transition.
p, recovery = read("com/vlessforu/vpn/service/AutoRecovery.smali")
if "teardownLocked()V" in recovery:
    raise SystemExit("AutoRecovery still closes the live TUN before failover")

# Non-active source ping persistence must be disk-only; touching _servers here
# changes the working pool to the last subscription in the fan-out loop.
p, repository = read("com/vlessforu/vpn/data/ServerRepository.smali")
mstart = repository.find(".method public static updatePingsForSubscription(")
mend = repository.find(".end method", mstart)
if mstart < 0 or mend < 0:
    raise SystemExit("Per-subscription ping updater missing")
per_source = repository[mstart:mend]
if "_servers" in per_source or "updateState" in per_source:
    raise SystemExit("Per-subscription ping persistence mutates the shared scan/UI pool")

# The actual scan entry point must build and pass the same full pool on every scan,
# not only when the synthetic row was first selected.
p, main_vm = read("com/vlessforu/vpn/ui/MainViewModel.smali")
scan_start = main_vm.find(".method public final testPingAll()V")
scan_end = main_vm.find(".end method", scan_start)
if scan_start < 0 or scan_end < 0:
    raise SystemExit("testPingAll method missing")
scan_method = main_vm[scan_start:scan_end]
if "rebuildScanPool()V" not in scan_method or "MainViewModel;->servers:Lkotlinx/coroutines/flow/ReadonlyStateFlow;" not in scan_method:
    raise SystemExit("Full scan does not rebuild the aggregate pool and consume the shared servers StateFlow")
if "getAllSubscriptionServers()Ljava/util/List;" in scan_method:
    raise SystemExit("Full scan redundantly rebuilds the aggregate after rebuildScanPool")

print("Live TUN is no longer torn down by reconnect retries; scan ping fan-out is single-shot.")
