#!/usr/bin/env python3
"""Dump the exact scan-source and subscription-row Compose paths from a decoded VFU APK."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith("smali")]

def find(rel):
    matches = [d / rel for d in dirs if (d / rel).is_file()]
    if not matches:
        print("MISSING", rel)
        return None
    return matches[0]

def methods(path):
    if path is None:
        return []
    src = path.read_text(encoding="utf-8", errors="replace")
    out = []
    for m in re.finditer(r"(?m)^\.method[^\n]*", src):
        end = src.find(".end method", m.start())
        if end < 0:
            continue
        out.append((m.group(0), src[m.start():end+11]))
    return out

def dump(rel, predicate, limit=12000):
    p = find(rel)
    print(f"\n===== FILE {rel} =====")
    if p is None:
        return
    selected = [(sig, body) for sig, body in methods(p) if predicate(sig, body)]
    if not selected:
        print("NO_MATCHING_METHOD")
    for sig, body in selected:
        print("\n----- " + sig + " -----")
        lines = body.splitlines()
        if len(lines) > 350:
            lines = lines[:170] + ["... TRUNCATED ..."] + lines[-150:]
        print("\n".join(lines))
        print("----- END METHOD -----")

dump("com/vlessforu/vpn/data/ServerRepository.smali",
     lambda sig, body: any(x in sig for x in (
         " loadServers(", " getAllSourceSubscriptions(", " getAllSubscriptionServers(",
         " updatePingsForSubscription(", " updatePingsAllSubscriptions(", " rebuildScanPool(",
         " withoutExcluded(")))
dump("com/vlessforu/vpn/ui/MainViewModel.smali",
     lambda sig, body: " testPingAll(" in sig)
dump("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali",
     lambda sig, body: "SubscriptionRow(" in body or "SubscriptionScanToggleUi;->show" in body, 1)
dump("com/vlessforu/vpn/ui/components/ServerCardKt.smali",
     lambda sig, body: "SubscriptionRow(" in sig)
dump("com/vlessforu/vpn/ui/components/ModeBarKt.smali",
     lambda sig, body: " SwitchRow(" in sig)
dump("com/vlessforu/vpn/ui/SubscriptionScanToggleUi.smali",
     lambda sig, body: " showCompact(" in sig)
dump("com/vlessforu/vpn/ui/SubscriptionScanToggleAction.smali",
     lambda sig, body: " invoke(" in sig)

# Save the full SubscriptionRow composable and its switch helper to a separate
# artifact file. The method is large, so the console preview above is truncated.
server_card = find("com/vlessforu/vpn/ui/components/ServerCardKt.smali")
mode_bar = find("com/vlessforu/vpn/ui/components/ModeBarKt.smali")
toggle_ui = find("com/vlessforu/vpn/ui/SubscriptionScanToggleUi.smali")
full_output = root.parent / "subscription-row-full.txt"
with full_output.open("w", encoding="utf-8") as out:
    for label, path, needle in (
        ("ServerCardKt.SubscriptionRow", server_card, " SubscriptionRow("),
        ("ModeBarKt.SwitchRow", mode_bar, " SwitchRow("),
        ("SubscriptionScanToggleUi.show", toggle_ui, " show("),
    ):
        out.write("\\n===== " + label + " =====\\n")
        if path is None:
            out.write("MISSING\\n")
            continue
        found = [(sig, body) for sig, body in methods(path) if needle in sig]
        if not found:
            out.write("NO_MATCH\\n")
        for sig, body in found:
            out.write(body + "\\n")

print("FULL_ROW_DUMP", full_output)

# Enumerate actual Compose Switch implementation descriptors and call sites.
print("\n===== COMPOSE SWITCH SYMBOLS =====")
count = 0
for d in dirs:
    for p in d.rglob("*.smali"):
        src = p.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(src.splitlines(), 1):
            if "SwitchKt;->Switch(" in line or "SwitchKt;->Switch$default(" in line:
                print(f"{p.relative_to(root)}:{line_no}: {line.strip()}")
                count += 1
                if count >= 80:
                    break
        if count >= 80:
            break
print("SWITCH_CALLSITE_COUNT", count)

# Show every direct call to the existing subscription row; this gives the precise
# parent composable and argument registers needed for a trailing inline control.
print("\n===== SUBSCRIPTION ROW CALLS =====")
count = 0
for d in dirs:
    for p in d.rglob("*.smali"):
        src = p.read_text(encoding="utf-8", errors="replace")
        if "ServerCardKt;->SubscriptionRow(" not in src:
            continue
        lines = src.splitlines()
        for i, line in enumerate(lines):
            if "ServerCardKt;->SubscriptionRow(" in line:
                print(f"\n{p.relative_to(root)}:{i+1}")
                print("\n".join(f"{n+1}: {lines[n]}" for n in range(max(0,i-18),min(len(lines),i+12))))
                count += 1
                if count >= 30:
                    break
        if count >= 30:
            break
print("SUBSCRIPTION_ROW_CALL_COUNT", count)

# Count relevant logic and identify all paths that still branch specially on BUILTIN.
print("\n===== SOURCE BRANCH COUNTS =====")
for rel in (
    "com/vlessforu/vpn/data/ServerRepository.smali",
    "com/vlessforu/vpn/ui/MainViewModel.smali",
):
    p = find(rel)
    if p is None:
        continue
    src = p.read_text(encoding="utf-8", errors="replace")
    print(rel,
          "isBuiltin=", src.count("->isBuiltin()Z"),
          "scanStore=", src.count("SubscriptionScanStore;->isEnabled"),
          "sourceList=", src.count("getAllSourceSubscriptions()Ljava/util/List;"),
          "excluded=", src.count("withoutExcluded(Ljava/util/List;Ljava/util/Set;)Ljava/util/List;"))
print("DIAGNOSTIC_COMPLETE")


# Inspect the actual APK whitelist transport-selection state machine. These methods
# are separate from ESAP candidate ranking and can alter the network used by scans.
probe_out = root.parent / "network-probe-diagnostics.txt"
with probe_out.open("w", encoding="utf-8") as out:
    out.write("===== NETWORK PROBE METHODS =====\n")
    for d in dirs:
        for path in sorted((d / "com/vlessforu/vpn/net").glob("NetworkProbe*.smali")):
            out.write("\n===== " + str(path.relative_to(root)) + " =====\n")
            for sig, body in methods(path):
                if any(token in sig + body for token in (
                    "whitelistForServerChoice", "confirmWhitelist",
                    "getManualWhitelistTransport", "getManualWhitelist",
                    "whitelistMode", "Whitelist", "whitelist",
                    "RESTRICTED_LTE", "LTE/5G"
                )):
                    out.write(body + "\n")
    out.write("\n===== NETWORK PROBE CALL SITES =====\n")
    needles = (
        "NetworkProbe;->whitelistForServerChoice",
        "NetworkProbe;->confirmWhitelist",
        "NetworkProbe;->getManualWhitelistTransport",
        "NetworkProbe;->getManualWhitelist",
        "NetworkProbe;->get_whitelistMode",
        "NetworkProbe;->get_whitelistMode$delegate",
    )
    count = 0
    for d in dirs:
        for path in d.rglob("*.smali"):
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(n in line for n in needles):
                    out.write("\n--- " + str(path.relative_to(root)) + ":" + str(i+1) + " ---\n")
                    out.write("\n".join(str(j+1) + ": " + lines[j] for j in range(max(0,i-8),min(len(lines),i+13))) + "\n")
                    count += 1
                    if count >= 150:
                        break
            if count >= 150:
                break
    out.write("\nCALL_SITE_COUNT " + str(count) + "\n")

# The actual main-screen quick-refresh click path is also needed to route it
# through refreshAllSubscriptions rather than refreshing only the active source.
refresh_out = root.parent / "main-refresh-diagnostics.txt"
with refresh_out.open("w", encoding="utf-8") as out:
    needles = (
        "checkForUpdates(", "refreshSubscription(",
        "refreshAllSubscriptions(", "RefreshAllSubscriptionsAction",
        "refreshFromNetwork-BWLJW6A"
    )
    count = 0
    for d in dirs:
        for path in d.rglob("*.smali"):
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(n in line for n in needles):
                    out.write("\n--- " + str(path.relative_to(root)) + ":" + str(i+1) + " ---\n")
                    out.write("\n".join(str(j+1) + ": " + lines[j] for j in range(max(0,i-10),min(len(lines),i+15))) + "\n")
                    count += 1
                    if count >= 180:
                        break
            if count >= 180:
                break
    out.write("\nREFRESH_CALL_SITE_COUNT " + str(count) + "\n")


# Full method dumps for the automatic connection/selection route, distinct from
# the manual testPingAll path. These establish whether whitelist mode bypasses
# the merged server pool or reloads only the active/builtin source.
deep_out = root.parent / "deep-scan-path-diagnostics.txt"
targets = (
    ("com/vlessforu/vpn/data/ServerRepository.smali", (
        " loadServers(", " getCurrent(", " getAllSourceSubscriptions(",
        " getAllSubscriptionServers(", " rebuildScanPool(",
        " refreshFromNetwork-BWLJW6A("
    )),
    ("com/vlessforu/vpn/service/VlessForUVpnService.smali", (
        " establishPrimary(", " handleGroupFailure(", " startOptimizer(",
        " connect(", " select"
    )),
    ("com/vlessforu/vpn/servers/ServerSelector.smali", ()),
    ("com/vlessforu/vpn/servers/FetchTunnel.smali", ()),
    ("com/vlessforu/vpn/ui/MainViewModel$addTunnels$2.smali", ()),
    ("com/vlessforu/vpn/ui/MainActivityKt$$ExternalSyntheticLambda25.smali", ()),
)
with deep_out.open("w", encoding="utf-8") as out:
    for rel, needles in targets:
        p = find(rel)
        out.write("\n===== " + rel + " =====\n")
        if p is None:
            continue
        selected = [(sig, body) for sig, body in methods(p)
                    if not needles or any(n in sig for n in needles)]
        if not selected:
            out.write("NO_SELECTED_METHODS\n")
        for sig, body in selected:
            out.write("\n----- " + sig + " -----\n")
            out.write(body + "\n")
    out.write("\n===== REPOSITORY/SELECTOR CALL SITES =====\n")
    needles = (
        "ServerRepository;->loadServers(",
        "ServerRepository;->getCurrent(",
        "ServerRepository;->getAllSubscriptionServers(",
        "SubscriptionStore;->getActive(",
        "NetworkProbe;->whitelistForServerChoice(",
        "ServerSelector;->",
        "FetchTunnel;->",
    )
    count = 0
    for d in dirs:
        for path in d.rglob("*.smali"):
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(n in line for n in needles):
                    out.write("\n--- " + str(path.relative_to(root)) + ":" + str(i+1) + " ---\n")
                    out.write("\n".join(str(j+1) + ": " + lines[j]
                                        for j in range(max(0,i-12),min(len(lines),i+18))) + "\n")
                    count += 1
                    if count >= 500:
                        break
            if count >= 500:
                break
    out.write("\nCALL_SITE_COUNT " + str(count) + "\n")

# All call sites for the main screen refresh lambda reveal which branch instance
# is the primary quick-refresh button versus background/update checks.
main_out = root.parent / "main-refresh-full-diagnostics.txt"
with main_out.open("w", encoding="utf-8") as out:
    needles = (
        "MainActivityKt$$ExternalSyntheticLambda25;-><init>",
        "MainActivityKt$$ExternalSyntheticLambda25",
        "MainViewModel;->refreshSubscription",
        "MainViewModel;->refreshAllSubscriptions",
        "refreshSubscription$default",
    )
    count = 0
    for d in dirs:
        for path in d.rglob("*.smali"):
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(n in line for n in needles):
                    out.write("\n--- " + str(path.relative_to(root)) + ":" + str(i+1) + " ---\n")
                    out.write("\n".join(str(j+1) + ": " + lines[j]
                                        for j in range(max(0,i-16),min(len(lines),i+22))) + "\n")
                    count += 1
                    if count >= 250:
                        break
            if count >= 250:
                break
    out.write("\nCALL_SITE_COUNT " + str(count) + "\n")


# Activity quick-update handler: expose its concrete implementation for validation.
activity_out = root.parent / "activity-refresh-diagnostics.txt"
with activity_out.open("w", encoding="utf-8") as out:
    for rel in ("com/vlessforu/vpn/ui/MainActivity.smali", "com/vlessforu/vpn/ui/MainViewModel.smali"):
        p = find(rel)
        out.write("\n===== " + rel + " =====\n")
        if p is None:
            continue
        needles = ("handleUpdateSubscription(", "btnUpdateSubQuick", "refreshAllSubscriptions(", "refreshSubscription(")
        for sig, body in methods(p):
            if any(n in sig for n in needles):
                out.write("\n----- " + sig + " -----\n" + body + "\n")
    out.write("\n===== MATERIAL BUTTON CALL SITES =====\n")
    n = 0
    for d in dirs:
        for p in d.rglob("*.smali"):
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(x in line for x in ("ButtonKt;->Button(", "ButtonKt;->OutlinedButton(", "CardKt;->TextButton(")):
                    out.write("\n--- " + str(p.relative_to(root)) + ":" + str(i+1) + " ---\n")
                    out.write("\n".join(str(j+1) + ": " + lines[j] for j in range(max(0,i-18),min(len(lines),i+12))) + "\n")
                    n += 1
                    if n >= 150:
                        break
            if n >= 150:
                break
    out.write("\nBUTTON_CALLSITE_COUNT " + str(n) + "\n")
