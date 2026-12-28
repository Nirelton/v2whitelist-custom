#!/usr/bin/env python3
from pathlib import Path
import sys

root = Path(sys.argv[1])
out = Path(sys.argv[2])
targets = [
    "com/vlessforu/vpn/ui/components/ServerCardKt.smali",
    "com/vlessforu/vpn/ui/components/ModeBarKt.smali",
    "com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali",
    "com/vlessforu/vpn/ui/components/ModeToggleSwitchKt$$ExternalSyntheticLambda0.smali",
    "androidx/compose/material3/SegmentedButtonDefaults.smali",
    "androidx/compose/material3/SegmentedButtonDefaultsKt.smali",
    "androidx/compose/material3/SegmentedButtonDefaults$ExternalSyntheticLambda0.smali",
    "androidx/compose/foundation/text/TextFieldScrollKt$ExternalSyntheticLambda0.smali",
    "com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali",
    "com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda1.smali",
    "kotlin/collections/AbstractMap$$ExternalSyntheticLambda0.smali",
]
terms = (
    "ModeToggleSwitch", "SwitchRow", "ModeBar(",
    "SegmentedButtonDefaults$$ExternalSyntheticLambda0", "ModeToggleSwitch", "onWhitelistChanged",
)
with out.open("w", encoding="utf-8") as dst:
    for rel in targets:
        matches = list(root.glob("smali*/" + rel))
        if not matches:
            dst.write(f"\n===== MISSING {rel} =====\n")
            continue
        for path in matches:
            text = path.read_text(encoding="utf-8", errors="replace")
            dst.write(f"\n===== FULL {path.relative_to(root)} =====\n")
            if path.name in {
                "SegmentedButtonDefaults$$ExternalSyntheticLambda0.smali",
                "ModeToggleSwitchKt$$ExternalSyntheticLambda0.smali",
                "TextFieldScrollKt$$ExternalSyntheticLambda0.smali",
            }:
                dst.write(text)
                continue
            lines = text.splitlines()
            selected = set()
            for i, line in enumerate(lines):
                if any(term in line for term in terms):
                    start = i
                    while start > 0 and not lines[start].startswith(".method "):
                        start -= 1
                    end = i
                    while end < len(lines) and lines[end] != ".end method":
                        end += 1
                    selected.update(range(start, min(end + 1, len(lines))))
            if not selected:
                dst.write("NO MATCHING METHODS\n")
            else:
                last = -2
                for i in sorted(selected):
                    if i > last + 1:
                        dst.write("...\n")
                    dst.write(f"{i+1}: {lines[i]}\n")
                    last = i
print(f"Wrote {out}")
