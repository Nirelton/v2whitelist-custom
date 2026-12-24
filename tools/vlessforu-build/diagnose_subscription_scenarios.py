#!/usr/bin/env python3
from pathlib import Path
import sys
root = Path(sys.argv[1])
targets = [
    ("SmartServerSelector.smali", "filterServerPairs("),
    ("SubscriptionHelper.smali", "getSubScenariosMap()"),
]
for filename, needle in targets:
    matches = list(root.glob("smali*/**/" + filename))
    print(f"===== DIAGNOSTIC {filename}: {len(matches)} matches =====")
    for path in matches:
        data = path.read_text(encoding="utf-8")
        pos = data.find(needle)
        if pos < 0:
            print("METHOD NOT FOUND", path)
            continue
        start = data.rfind(".method ", 0, pos)
        end = data.find(".end method", pos)
        print("PATH", path)
        print(data[start:end + len(".end method")])
