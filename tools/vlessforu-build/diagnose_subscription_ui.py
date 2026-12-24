#!/usr/bin/env python3
"""Find the actual subscription-add UI and its callback wiring in the VFU APK."""
from pathlib import Path
import re, sys

root = Path(sys.argv[1])
needles = ("подпис", "добавить", "включить", "url", "ссылка", "subscription")
for path in sorted(root.glob("smali*/com/vlessforu/vpn/**/*.smali")):
    data = path.read_text(encoding="utf-8", errors="replace")
    hits = []
    for line_no, line in enumerate(data.splitlines(), 1):
        if "const-string" in line and any(n in line.lower() for n in needles):
            hits.append((line_no, line.strip()))
    if not hits:
        continue
    methods = list(re.finditer(r"(?m)^\.method[^\n]*", data))
    selected = []
    for match in methods:
        start = match.start()
        end = data.find(".end method", start)
        if end < 0:
            continue
        body = data[start:end]
        if any(n in body.lower() for n in needles):
            selected.append(body + ".end method")
    if hits or selected:
        print("\n### " + str(path.relative_to(root)))
        for line_no, line in hits:
            print(f"STRING {line_no}: {line}")
        for body in selected:
            print("----- METHOD -----")
            print(body)
