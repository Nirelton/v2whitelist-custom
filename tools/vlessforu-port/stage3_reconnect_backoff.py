#!/usr/bin/env python3
"""Stage 3A: shorten VlessForU 2.2.0 failover backoff without changing tunnel lifecycle."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()
path = root / "smali/com/vlessforu/vpn/service/VlessForUVpnService.smali"
source = path.read_text(encoding="utf-8")

start = source.find(".method static constructor <clinit>()V")
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ERROR: VlessForUVpnService <clinit> not found")
method = source[start:end]

array_pattern = re.compile(
    r"(?P<count>    const/4 v(?P<reg>\\d+), 0x5\\n"
    r"(?:.*\\n){0,8}?    new-array v(?P=reg), v(?P=reg), \\[J\\n"
    r"(?:.*\\n){0,8}?    fill-array-data v(?P=reg), :array_0\\n)",
    re.MULTILINE,
)
matches = list(array_pattern.finditer(method))
if len(matches) != 1:
    raise SystemExit(f"ERROR: expected one five-entry failover array initializer, found {len(matches)}")

array_data = re.compile(
    r"(?m)^    :array_0\\n    \\.array-data 8\\n"
    r"        0x0\\n"
    r"        0x1388\\n"
    r"        0x3a98\\n"
    r"        0x7530\\n"
    r"        0xea60\\n"
    r"    \\.end array-data$"
)
if len(array_data.findall(method)) != 1:
    raise SystemExit("ERROR: expected exact backoff values [0, 5000, 15000, 30000, 60000] ms")

match = matches[0]
replacement = match.group(0).replace("0x5", "0x3", 1)
method = method[:match.start()] + replacement + method[match.end():]
method, n = array_data.subn(
    "    :array_0\\n    .array-data 8\\n"
    "        0x0\\n"
    "        0x1388\\n"
    "        0x3a98\\n"
    "    .end array-data",
    method,
    count=1,
)
if n != 1:
    raise SystemExit("ERROR: failover array data replacement failed")

source = source[:start] + method + source[end:]
path.write_text(source, encoding="utf-8")

# Postflight: exactly three delays, with the original 0/5/15 second values.
check = path.read_text(encoding="utf-8")
if "0x7530" in method or "0xea60" in method:
    raise SystemExit("ERROR: 30s/60s backoff tiers remain")
if method.count("0x1388") != 1 or method.count("0x3a98") != 1:
    raise SystemExit("ERROR: unexpected failover backoff values")
if "FAILOVER_BACKOFF_MS:[J" not in check:
    raise SystemExit("ERROR: failover field missing after patch")
print("STAGE3A_BACKOFF_OK values_ms=0,5000,15000; tunnel lifecycle unchanged")
