#!/usr/bin/env python3
"""Apply narrowly scoped VlessForU stability patches to decoded Apktool tree."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
target = root / "smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
text = target.read_text(encoding="utf-8")

pattern = re.compile(
    r"(:array_0\s*\n\s*\.array-data 8\s*\n)(.*?)(\s*\.end array-data)",
    re.S,
)
match = pattern.search(text)
if not match:
    raise SystemExit("FAILOVER_BACKOFF_MS array not found; refusing unsafe patch")

values = re.findall(r"^\s*(0x[0-9a-fA-F]+|0x0)\s*$", match.group(2), re.M)
expected = ["0x0", "0x1388", "0x3a98", "0x7530", "0xea60"]
if values != expected:
    raise SystemExit(f"Unexpected failover schedule {values!r}; refusing to patch")

replacement = (
    match.group(1)
    + "        0x0\n"
    + "        0x1388\n"
    + "        0x3a98\n"
    + "        0x7530\n"
    + match.group(3)
)
text = text[:match.start()] + replacement + text[match.end():]

# The array length is declared immediately before fill-array-data.
length_pattern = re.compile(
    r"(const/4 v0, )0x5(\s*\n\s*\.line 52\s*\n\s*\.line 53\s*\n\s*new-array v0, v0, \[J)"
)
text, count = length_pattern.subn(r"\g<1>0x4\2", text, count=1)
if count != 1:
    raise SystemExit("Could not safely adjust failover array length")

target.write_text(text, encoding="utf-8")
check = re.search(pattern, text)
new_values = re.findall(r"^\s*(0x[0-9a-fA-F]+|0x0)\s*$", check.group(2), re.M) if check else []
if new_values != ["0x0", "0x1388", "0x3a98", "0x7530"]:
    raise SystemExit(f"Post-patch verification failed: {new_values!r}")
print("Patched failover backoff: 0s, 5s, 15s, 30s (60s removed).")
