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

# Android 14+ requires the service's declared FGS type to include SPECIAL_USE
# when the app calls startForeground(..., FOREGROUND_SERVICE_TYPE_SPECIAL_USE).
# The original APK omitted this declaration, causing an immediate Android 16 crash.
service_re = re.compile(
    r'(<service\b(?=[^>]*android:name="(?:com\.vlessforu\.vpn\.)?service\.VlessForUVpnService")[^>]*)(>)'
)
def declare_special_use(match):
    opening = match.group(1)
    closing = match.group(2)
    attr = re.search(r'android:foregroundServiceType="([^"]*)"', opening)
    flag_values = {
        "dataSync": 0x1, "mediaPlayback": 0x2, "phoneCall": 0x4,
        "location": 0x8, "connectedDevice": 0x10, "mediaProjection": 0x20,
        "camera": 0x40, "microphone": 0x80, "specialUse": 0x40000000,
    }
    flags = 0x40000000
    if attr:
        for name in attr.group(1).split("|"):
            name = name.strip()
            if name in flag_values:
                flags |= flag_values[name]
            elif name.startswith("0x"):
                flags |= int(name, 16)
            elif name.isdigit():
                flags |= int(name)
    numeric_type = f'android:foregroundServiceType="0x{flags:08x}"'
    if attr:
        opening = opening[:attr.start()] + numeric_type + opening[attr.end():]
    else:
        opening += " " + numeric_type
    return opening + closing

xml, service_count = service_re.subn(declare_special_use, xml, count=1)
if service_count != 1:
    raise SystemExit("Could not locate VlessForUVpnService manifest declaration")

# Declare the matching permission once.
if "android.permission.FOREGROUND_SERVICE_SPECIAL_USE" not in xml:
    permission = '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />\n'
    anchor = '    <application'
    if anchor not in xml:
        raise SystemExit("Manifest application anchor changed")
    xml = xml.replace(anchor, permission + anchor, 1)

# SPECIAL_USE requires a subtype explanation as a service property.
service_open = service_re.search(xml)
if not service_open:
    raise SystemExit("VlessForUVpnService declaration disappeared after patch")
start = service_open.start()
close = xml.find("</service>", service_open.end())
if close < 0:
    raise SystemExit("VlessForUVpnService closing tag not found")
service_body = xml[service_open.end():close]
prop = 'android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE"'
if prop not in service_body:
    property_xml = (
        '\n            <property android:name="android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE" '
        'android:value="VPN connection and automatic network recovery" />\n        '
    )
    xml = xml[:close] + property_xml + xml[close:]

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
final_manifest = manifest.read_text(encoding="utf-8")
if f'package="{new}"' not in final_manifest:
    raise SystemExit("Package identity verification failed")
if old in final_manifest:
    raise SystemExit("Old package identity remains in manifest")
if 'android:foregroundServiceType="0x40000000"' not in final_manifest:
    raise SystemExit("SPECIAL_USE foreground service type missing")
if "android.permission.FOREGROUND_SERVICE_SPECIAL_USE" not in final_manifest:
    raise SystemExit("SPECIAL_USE foreground service permission missing")
if 'android.app.PROPERTY_SPECIAL_USE_FGS_SUBTYPE' not in final_manifest:
    raise SystemExit("SPECIAL_USE foreground service subtype missing")

# Keep Android version metadata consistent with the custom app identity.
apktool_yml = root / "apktool.yml"
yml = apktool_yml.read_text(encoding="utf-8")
yml, version_count = re.subn(r"(?m)^(\s*versionName:\s*).+$", r"\g<1>3.0-custom", yml, count=1)
if version_count != 1:
    raise SystemExit("Could not update apktool versionName")
yml, code_count = re.subn(r"(?m)^(\s*versionCode:\s*).+$", r"\g<1>300", yml, count=1)
if code_count != 1:
    raise SystemExit("Could not update apktool versionCode")
apktool_yml.write_text(yml, encoding="utf-8")
print(f"Renamed package {old} -> {new}; added SPECIAL_USE FGS declaration; updated {label_count} app-name resource(s).")
