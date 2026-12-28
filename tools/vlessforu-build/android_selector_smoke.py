#!/usr/bin/env python3
"""Navigate first-run UI and exercise the four selector hit areas on Android 15."""
from pathlib import Path
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
APP = "com.vlessforu.vpn.custom"

def run(args, timeout=15, check=False, capture=False):
    return subprocess.run(
        args, timeout=timeout, check=check,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.PIPE if capture else subprocess.DEVNULL,
        text=capture,
    )

def dump_ui(name):
    remote = "/sdcard/" + name
    run(["adb", "shell", "uiautomator", "dump", remote], timeout=20)
    local = out / name
    run(["adb", "pull", remote, str(local)], timeout=10)
    if not local.exists():
        raise SystemExit("FAIL: UI hierarchy was not captured: " + name)
    try:
        return ET.parse(local).getroot()
    except ET.ParseError as exc:
        raise SystemExit("FAIL: malformed UI hierarchy " + name + ": " + str(exc))

def node_text(node):
    return (node.attrib.get("text", "") + " " + node.attrib.get("content-desc", "")).strip()

def bounds_center(node):
    m = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.attrib.get("bounds", ""))
    if not m:
        return None
    x1, y1, x2, y2 = map(int, m.groups())
    return ((x1 + x2) // 2, (y1 + y2) // 2)

def find_node(root, phrases):
    phrases = [p.casefold() for p in phrases]
    for node in root.iter("node"):
        value = node_text(node).casefold()
        if value and any(p in value for p in phrases):
            center = bounds_center(node)
            if center:
                return node, center
    return None, None

def tap(point, label):
    if not point:
        raise SystemExit("FAIL: no tap coordinates for " + label)
    run(["adb", "shell", "input", "tap", str(point[0]), str(point[1])], timeout=10, check=True)
    print("TAP", label, point[0], point[1])

def screenshot(name):
    path = out / name
    with path.open("wb") as f:
        subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f, stderr=subprocess.DEVNULL, timeout=10, check=False)

def assert_app_alive(stage):
    p = run(["adb", "shell", "pidof", APP], timeout=10, capture=True)
    if p.returncode != 0 or not p.stdout.strip():
        raise SystemExit("FAIL: VFU process died after " + stage)
    return p.stdout.strip()

# The first-run screen requires the built-in subscription feed. Network access in
# hosted emulators can be intermittent, so retry the feed before entering the app.
root = dump_ui("vfu-onboarding-window.xml")
for attempt in range(5):
    node, point = find_node(root, ["Continue without restarting"])
    if node is not None:
        tap(point, "continue onboarding")
        time.sleep(5)
        break
    retry_node, retry_point = find_node(root, ["Try again"])
    if retry_node is None:
        print("INFO: no first-run gate or retry control present")
        break
    tap(retry_point, "retry built-in subscription " + str(attempt + 1))
    time.sleep(8)
    root = dump_ui("vfu-onboarding-window.xml")
else:
    raise SystemExit("FAIL: built-in subscription did not update after five retries")

root = dump_ui("vfu-main-window.xml")
labels = ["WARP", "BLACK", "WHITE", "AUTO"]
text_values = [node_text(n).upper() for n in root.iter("node")]
missing = [label for label in labels if not any(label in value for value in text_values)]
if missing:
    node, point = find_node(root, ["Automatic server choice", "Fastest:", "Choose server"])
    if node is not None:
        tap(point, "open server selector")
    else:
        # The card is centered in the home content on the 1080x1920 Pixel 2 AVD.
        tap((540, 1115), "open server selector fallback")
    time.sleep(5)
    root = dump_ui("vfu-selector-window.xml")
    text_values = [node_text(n).upper() for n in root.iter("node")]
    missing = [label for label in labels if not any(label in value for value in text_values)]
else:
    print("INFO: four-mode selector is visible directly on the home screen")
    root = dump_ui("vfu-selector-window.xml")

screenshot("vfu-selector-screen.png")
if missing:
    raise SystemExit("FAIL: selector labels not exposed after navigation: " + ", ".join(missing))

# Save the four hit-area centers from the selector tree once. The row does not
# move when its selected segment changes, so avoid repeated slow UIAutomator dumps.
points = {}
nodes = {}
for label in labels:
    node, point = find_node(root, [label])
    if node is None:
        raise SystemExit("FAIL: selector segment disappeared: " + label)
    nodes[label] = node
    points[label] = point

# The label itself must expose an independent clickable semantic node. A tap
# landing somewhere inside a shared half-row is not proof of four-way control.
not_clickable = [label for label in ("BLACK", "WHITE", "AUTO")
                 if nodes[label].attrib.get("clickable", "false").lower() != "true"]
if not_clickable:
    raise SystemExit("FAIL: BLACK/WHITE/AUTO do not expose independent click targets: "
                     + ", ".join(not_clickable))

# No WARP profile exists in a clean hosted emulator. WARP must therefore
# expose a label but must not be clickable.
if nodes["WARP"].attrib.get("clickable", "false").lower() == "true":
    raise SystemExit("FAIL: WARP is clickable without an imported WARP profile")

run(["adb", "logcat", "-c"], timeout=10)
sequence = [("WHITE", 2), ("AUTO", 3), ("BLACK", 1),
            ("WHITE", 2), ("AUTO", 3)]
for label, expected_mode in sequence:
    tap(points[label], label)
    time.sleep(2)
    assert_app_alive(label)
    screenshot("vfu-after-" + label.lower() + "-" + str(expected_mode) + ".png")

mode_logs = run(["adb", "logcat", "-d", "-v", "brief", "-s", "VFU_MODE:I"],
                timeout=20, capture=True).stdout or ""
observed = []
for line in mode_logs.splitlines():
    if "I/VFU_MODE(" in line and "):" in line:
        payload = line.split("):", 1)[1].strip()
        if payload.isdigit():
            observed.append(int(payload))
if observed != [mode for _, mode in sequence]:
    raise SystemExit("FAIL: mode state did not follow repeated taps; expected "
                     + repr([mode for _, mode in sequence]) + ", got " + repr(observed))

logs = run(["adb", "logcat", "-d", "-v", "brief", "-s", "AndroidRuntime:E"],
           timeout=20, capture=True).stdout or ""
if re.search(r"FATAL EXCEPTION|VerifyError|NoClassDefFoundError|NoSuchMethodError|NoSuchFieldError", logs):
    raise SystemExit("FAIL: Android runtime exception while exercising selector modes")
print("PASS: four independent click targets; WARP disabled without profiles; "
      "BLACK/WHITE/AUTO state persisted across repeated taps; VFU stayed alive.")
