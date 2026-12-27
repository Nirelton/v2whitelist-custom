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
    super_match = re.search(r"(?m)^\\.super\\s+(L[^;]+;)", text)
    classes[descriptor] = (methods, fields, super_match.group(1) if super_match else None, path)

source = helper.read_text(encoding="utf-8", errors="replace")
if "Dp;->constructor-impl(F)F" in source:
    raise SystemExit("FAIL: helper still calls stripped Dp.constructor-impl")
if "FourModeSwitchContent" not in source:
    raise SystemExit("FAIL: four-mode entry point missing")
if not re.search(r"(?m)^\\.method public static final FourModeSwitchContent\\(", source):
    raise SystemExit("FAIL: public static four-mode entry point missing")
if source.count(".method ") != source.count(".end method"):
    raise SystemExit("FAIL: unbalanced helper method blocks")

def has_method(owner, member):
    seen = set()
    while owner and owner not in seen:
        seen.add(owner)
        info = classes.get(owner)
        if not info:
            return False
        if member in info[0]:
            return True
        owner = info[2]
    return False

missing = []
for line_no, line in enumerate(source.splitlines(), 1):
    invoke = re.search(r"\\binvoke-[^ ]+\\s+\\{[^}]*\\},\\s*(L[^;]+;)->([^\\s]+)", line)
    if invoke:
        owner, member = invoke.group(1), invoke.group(2)
        if owner.startswith(("Lkotlin/", "Landroidx/compose/")):
            if owner not in classes:
                missing.append((line_no, owner, member, "class absent"))
            elif "(" in member and not has_method(owner, member):
                missing.append((line_no, owner, member, "method absent including superclass chain"))
    field = re.search(r"\\bsget-[^ ]+\\s+[^,]+,\\s*(L[^;]+;)->([^:]+):([^\\s]+)", line)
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

# The separately compiled helper must not depend on Kotlin Intrinsics bridges
# that the upstream R8 build may have stripped.
for forbidden in (
    "Intrinsics;->checkNotNullParameter",
    "Intrinsics;->checkNotNullExpressionValue",
    "Intrinsics;->checkNotNull",
):
    if forbidden in source:
        raise SystemExit(f"FAIL: helper references stripped Kotlin runtime bridge: {forbidden}")

print(f"PASS: helper structure valid; {len(classes)} APK classes indexed; all Kotlin/Compose calls and fields resolved.")
