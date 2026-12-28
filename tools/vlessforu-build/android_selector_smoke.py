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
    result = run(["adb", "exec-out", "screencap", "-p"], timeout=10, capture=True)
    if result.returncode == 0 and result.stdout:
        path.write_bytes(result.stdout.encode("latin1"))
    else:
        # Use a binary-safe subprocess path for screenshot bytes.
        with path.open("wb") as f:
            subprocess.run(["adb", "exec-out", "screencap", "-p"], stdout=f, stderr=subprocess.DEVNULL, timeout=10, check=False)

def assert_app_alive(stage):
    p = run(["adb", "shell", "pidof", APP], timeout=10, capture=True)
    if p.returncode != 0 or not p.stdout.strip():
        raise SystemExit("FAIL: VFU process died after " + stage)
    logs = run(["adb", "logcat", "-d", "-v", "brief"], timeout=20, capture=True).stdout or ""
    if re.search(r"FATAL EXCEPTION|VerifyError|NoClassDefFoundError|NoSuchMethodError|NoSuchFieldError", logs):
        raise SystemExit("FAIL: Android runtime exception after " + stage)
    return p.stdout.strip()

# First-run notification dialog is dismissed by the parent workflow. Continue past
# the welcome/update interstitial if it is still visible.
root = dump_ui("vfu-onboarding-window.xml")
node, point = find_node(root, ["Continue without restarting", "Continue"])
if node:
    tap(point, "continue onboarding")
    time.sleep(5)
else:
    print("INFO: onboarding continue control not present")

root = dump_ui("vfu-main-window.xml")
node, point = find_node(root, ["Automatic server choice", "Fastest:", "Choose server"])
if node:
    tap(point, "open server selector")
else:
    # The card is centered in the home content on the 1080x1920 Pixel 2 AVD.
    tap((540, 1115), "open server selector fallback")
time.sleep(5)

root = dump_ui("vfu-selector-window.xml")
screenshot("vfu-selector-screen.png")
labels = ["WARP", "BLACK", "WHITE", "AUTO"]
text_values = [node_text(n).upper() for n in root.iter("node")]
missing = [label for label in labels if not any(label in value for value in text_values)]
if missing:
    raise SystemExit("FAIL: selector labels not exposed after navigation: " + ", ".join(missing))

# Exercise each segment independently. Re-read bounds after every recomposition.
for label in labels:
    root = dump_ui("vfu-selector-window.xml")
    node, point = find_node(root, [label])
    if not node:
        raise SystemExit("FAIL: selector segment disappeared: " + label)
    tap(point, label)
    time.sleep(1)
    assert_app_alive(label)
    screenshot("vfu-after-" + label.lower() + ".png")

print("PASS: all four selector labels are present; each segment accepted a tap; VFU stayed alive.")
