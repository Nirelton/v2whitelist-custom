#!/usr/bin/env python3
"""Locate subscription-management Compose entry points in the upstream VFU APK."""
from pathlib import Path
import re, sys
root = Path(sys.argv[1])
patterns = ("Subscription", "Subscriptions", "MainViewModel", "ModeBar")
for path in sorted(root.glob("smali*/com/vlessforu/vpn/**/*.smali")):
    name = path.name
    if not any(p.lower() in name.lower() for p in patterns):
        continue
    data = path.read_text(encoding="utf-8", errors="replace")
    methods = re.findall(r"^\.method[^\n]*", data, re.M)
    if not methods:
        continue
    print("\n### " + str(path.relative_to(root)))
    for method in methods:
        print(method)
    # Print references to subscription row/card composables and callback types.
    refs = sorted(set(re.findall(r"Lcom/vlessforu/vpn/[A-Za-z0-9_/$]+;", data)))
    for ref in refs:
        if any(p.lower() in ref.lower() for p in ("subscription", "subscriptions")):
            print("REF " + ref)
