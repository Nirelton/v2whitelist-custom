#!/usr/bin/env python3
"""Fail-closed structural and ABI linkage checks for injected helper Smali."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
helper = Path(sys.argv[2])
if not root.is_dir() or not helper.is_file():
    raise SystemExit("FAIL: decoded APK or helper Smali is missing")

classes = {}
for path in root.glob("smali*/**/*.smali"):
    text = path.read_text(encoding="utf-8", errors="replace")
    cls = re.search(r"(?m)^\\.class\\s+.*?(L[^;]+;)$", text)
    if not cls:
        continue
    descriptor = cls.group(1)
    methods = set(re.findall(r"(?m)^\\.method\\s+.*?\\s([^\\s(]+\\([^\\n]*?\\)[^\\s]+)$", text))
    fields = set(re.findall(r"(?m)^\\.field\\s+.*?\\s([^\\s:]+):([^\\s=]+)", text))
    classes[descriptor] = (methods, fields, path)

source = helper.read_text(encoding="utf-8", errors="replace")
if "Dp;->constructor-impl(F)F" in source:
    raise SystemExit("FAIL: helper still calls stripped Dp.constructor-impl")
if "FourModeSwitchContent" not in source:
    raise SystemExit("FAIL: four-mode entry point missing")
if not re.search(r"(?m)^\\.method public static final FourModeSwitchContent\\(", source):
    raise SystemExit("FAIL: public static four-mode entry point missing")
if source.count(".method ") != source.count(".end method"):
    raise SystemExit("FAIL: unbalanced helper method blocks")

# Validate every Kotlin and Compose method/field call against the actual host
# APK, not merely against the versions used to compile the helper.
missing = []
for line_no, line in enumerate(source.splitlines(), 1):
    invoke = re.search(r"\\binvoke-[^ ]+\\s+\\{[^}]*\\},\\s*(L[^;]+;)->([^\\s]+)", line)
    if invoke:
        owner, member = invoke.group(1), invoke.group(2)
        if owner.startswith(("Lkotlin/", "Landroidx/compose/")):
            if owner not in classes:
                missing.append((line_no, owner, member, "class absent"))
            elif "(" in member and member not in classes[owner][0]:
                missing.append((line_no, owner, member, "method absent"))
    field = re.search(r"\\bsget-(?:object|boolean|byte|char|short|wide|[^ ]+)\\s+[^,]+,\\s*(L[^;]+;)->([^:]+):([^\\s]+)", line)
    if field:
        owner, name, typ = field.groups()
        if owner.startswith(("Lkotlin/", "Landroidx/compose/")):
            if owner not in classes:
                missing.append((line_no, owner, name + ":" + typ, "class absent"))
            elif (name, typ) not in classes[owner][1]:
                missing.append((line_no, owner, name + ":" + typ, "field absent"))

if missing:
    for item in missing[:150]:
        print("UNRESOLVED ABI REFERENCE:", *item)
    raise SystemExit(f"FAIL: {len(missing)} unresolved Kotlin/Compose ABI references")

sigs = re.findall(r"(?m)^\\.method\\s+.*?\\s([^\\s(]+\\([^\\n]*?\\)[^\\s]+)$", source)
if len(sigs) != len(set(sigs)):
    raise SystemExit("FAIL: duplicate helper method signatures")

print(f"PASS: helper structure valid; {len(classes)} APK classes indexed; all Kotlin/Compose calls and fields resolved.")
