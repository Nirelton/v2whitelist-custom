#!/usr/bin/env python3
"""Give the side-by-side custom build its own Android application identity."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
old = "com.vlessforu.vpn.debug"
new = "com.vlessforu.vpn.custom"
manifest = root / "AndroidManifest.xml"
xml = manifest.read_text(encoding="utf-8")

if f'package="{old}"' not in xml:
    raise SystemExit("Unexpected manifest package; refusing identity rewrite")

# Update package identity and package-scoped permissions/provider authorities.
xml = xml.replace(f'package="{old}"', f'package="{new}"', 1)
xml = xml.replace(old, new)
xml = re.sub(r'android:versionName="[^"]+"', 'android:versionName="3.0-custom"', xml, count=1)
manifest.write_text(xml, encoding="utf-8")

# Change the launcher/app label in every localized resource variant.
label_count = 0
for strings in (root / "res").glob("values*/strings.xml"):
    data = strings.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'(<string\s+name="app_name"[^>]*>).*?(</string>)',
        r'\g<1>VlessForU 3.0 Custom\g<2>',
        data,
        count=1,
        flags=re.S,
    )
    if count:
        strings.write_text(updated, encoding="utf-8")
        label_count += 1

if label_count == 0:
    raise SystemExit("No app_name resource found; refusing incomplete rename")
if f'package="{new}"' not in manifest.read_text(encoding="utf-8"):
    raise SystemExit("Package identity verification failed")
if old in xml:
    raise SystemExit("Old package identity remains in manifest")
# Keep Android version metadata consistent with the custom app identity.
apktool_yml = root / "apktool.yml"
yml = apktool_yml.read_text(encoding="utf-8")
yml, version_count = re.subn(r"(?m)^(\\s*versionName:\\s*).+$", r"\\g<1>3.0-custom", yml, count=1)
if version_count != 1:
    raise SystemExit("Could not update apktool versionName")
yml, code_count = re.subn(r"(?m)^(\\s*versionCode:\\s*).+$", r"\\g<1>300", yml, count=1)
if code_count != 1:
    raise SystemExit("Could not update apktool versionCode")
apktool_yml.write_text(yml, encoding="utf-8")
print(f"Renamed package {old} -> {new}; updated {label_count} app-name resource(s).")
