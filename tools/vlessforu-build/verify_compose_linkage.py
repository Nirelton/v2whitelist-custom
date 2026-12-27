#!/usr/bin/env python3
"""Fail-closed structural and Compose linkage checks for the injected helper."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
helper = Path(sys.argv[2])
if not root.is_dir() or not helper.is_file():
    raise SystemExit("FAIL: decoded APK or helper Smali is missing")

# Index declarations from every dex directory, not only classes.dex.
classes = {}
for path in root.glob("smali*/**/*.smali"):
    text = path.read_text(encoding="utf-8", errors="replace")
    cls = re.search(r"(?m)^\.class\s+.*?(L[^;]+;)$", text)
    if not cls:
        continue
    descriptor = cls.group(1)
    methods = set(re.findall(r"(?m)^\.method\s+.*?\s([^\s(]+\([^\n]*?\)[^\s]+)$", text))
    fields = set(re.findall(r"(?m)^\.field\s+.*?\s([^\s:]+):([^\s=]+)", text))
    classes[descriptor] = (methods, fields, path)

source = helper.read_text(encoding="utf-8", errors="replace")
if "Dp;->constructor-impl(F)F" in source:
    raise SystemExit("FAIL: helper still calls stripped Dp.constructor-impl")
if "FourModeSwitchContent" not in source:
    raise SystemExit("FAIL: four-mode entry point missing")
if not re.search(r"(?m)^\.method public static final FourModeSwitchContent\(", source):
    raise SystemExit("FAIL: public static four-mode entry point missing")

# Any Compose class present in the APK must expose every helper method/field
# referenced by the helper. Missing classes are also fatal: they indicate an
# incompatible Compose dependency or an incomplete APK decode.
missing = []
for line_no, line in enumerate(source.splitlines(), 1):
    m = re.search(r"L(androidx/compose/[^;]+;)->([^\s,]+)", line)
    if not m:
        continue
    descriptor, member = "L" + m.group(1), m.group(2)
    if "->" not in line:
        continue
    if "(" in member:
        signature = member
        if descriptor not in classes:
            missing.append((line_no, descriptor, signature, "class absent"))
        elif signature not in classes[descriptor][0]:
            missing.append((line_no, descriptor, signature, "method absent"))
    elif ":" in member:
        name, typ = member.split(":", 1)
        if descriptor not in classes:
            missing.append((line_no, descriptor, member, "class absent"))
        elif (name, typ) not in classes[descriptor][1]:
            missing.append((line_no, descriptor, member, "field absent"))

if missing:
    for item in missing[:100]:
        print("UNRESOLVED Compose reference:", *item)
    raise SystemExit(f"FAIL: {len(missing)} unresolved Compose references")

# Check basic class/method structure and duplicate method declarations.
if not source.startswith(".class "):
    raise SystemExit("FAIL: helper Smali has no class declaration")
if source.count(".method ") != source.count(".end method"):
    raise SystemExit("FAIL: unbalanced method blocks in helper")
sigs = re.findall(r"(?m)^\.method\s+.*?\s([^\s(]+\([^\n]*?\)[^\s]+)$", source)
if len(sigs) != len(set(sigs)):
    raise SystemExit("FAIL: duplicate helper method signatures")

print(f"PASS: helper structure valid; {len(classes)} APK classes indexed; all Compose method/field references resolved.")
