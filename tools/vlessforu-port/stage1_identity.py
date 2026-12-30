#!/usr/bin/env python3
"""Stage 1 identity patch for the pinned VlessForU 2.2.0 Apktool tree.

Corrected display identity: VFU title with a separate v3.2.c short-version label. Build paths are versioned r2; verification relies on patch anchors and aapt metadata.

This script intentionally changes only manifest identity, app label, and the
existing main-screen title string. It fails closed if the expected 2.2.0
anchors are absent or ambiguous.
"""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv[1]).resolve()
MANIFEST = ROOT / "AndroidManifest.xml"
EXPECTED_PACKAGE = "com.vlessforu.vpn.debug"
OUTPUT_PACKAGE = "com.vlessforu.vpn.custom"
ANDROID = "{http://schemas.android.com/apk/res/android}"

if not MANIFEST.is_file():
    raise SystemExit("ERROR: decoded AndroidManifest.xml not found")

raw = MANIFEST.read_text(encoding="utf-8")
if raw.count(EXPECTED_PACKAGE) != 5:
    raise SystemExit(
        f"ERROR: expected exactly 5 manifest package references, found {raw.count(EXPECTED_PACKAGE)}"
    )
if 'package="com.vlessforu.vpn.debug"' not in raw:
    raise SystemExit("ERROR: original manifest package anchor missing")
raw = raw.replace(EXPECTED_PACKAGE, OUTPUT_PACKAGE)
raw = raw.replace(
    f'package="{OUTPUT_PACKAGE}"',
    f'package="{OUTPUT_PACKAGE}" android:versionCode="320" android:versionName="3.2.0"',
    1,
)
MANIFEST.write_text(raw, encoding="utf-8")

strings_files = sorted((ROOT / "res").glob("values*/strings.xml"))
updated_labels = 0
for path in strings_files:
    tree = ET.parse(path)
    root = tree.getroot()
    changed = False
    for node in root.findall("string"):
        if node.get("name") == "app_name":
            node.text = "VFU"
            changed = True
            updated_labels += 1
    if changed:
        tree.write(path, encoding="utf-8", xml_declaration=True)

if updated_labels < 1:
    raise SystemExit("ERROR: app_name resource not found")

main_ui = ROOT / "smali/com/vlessforu/vpn/ui/MainActivityKt.smali"
if not main_ui.is_file():
    raise SystemExit("ERROR: expected MainActivityKt.smali not found")
smali = main_ui.read_text(encoding="utf-8")
title_anchor = 'const-string v6, "VlessForU"'
logo_anchor = 'const-string v7, "VlessForU Logo"'
if smali.count(title_anchor) != 1:
    raise SystemExit(f"ERROR: expected one main title anchor, found {smali.count(title_anchor)}")
if smali.count(logo_anchor) != 1:
    raise SystemExit(f"ERROR: expected one logo description anchor, found {smali.count(logo_anchor)}")
smali = smali.replace(title_anchor, 'const-string v6, "VFU"')
smali = smali.replace(logo_anchor, 'const-string v7, "VFU Logo"')
main_ui.write_text(smali, encoding="utf-8")

# The 2.2.0 build's visible short version is returned by AppUpdateManager.
# Change only its explicit fallback label; keep the technical manifest versionName 3.2.0.
update_manager = ROOT / "smali/com/vlessforu/vpn/core/AppUpdateManager.smali"
if not update_manager.is_file():
    raise SystemExit("ERROR: expected AppUpdateManager.smali not found")
update_smali = update_manager.read_text(encoding="utf-8")
version_anchor = 'const-string v0, "v2.2.0"'
if update_smali.count(version_anchor) != 1:
    raise SystemExit(f"ERROR: expected one visible short-version anchor, found {update_smali.count(version_anchor)}")
update_smali = update_smali.replace(version_anchor, 'const-string v0, "v3.2.c"')
update_manager.write_text(update_smali, encoding="utf-8")

# Verify all expected output values before allowing the build to continue.
check = MANIFEST.read_text(encoding="utf-8")
for token in (
    f'package="{OUTPUT_PACKAGE}"',
    'android:versionCode="320"',
    'android:versionName="3.2.0"',
    OUTPUT_PACKAGE + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION",
    OUTPUT_PACKAGE + ".provider",
    OUTPUT_PACKAGE + ".androidx-startup",
):
    if token not in check:
        raise SystemExit(f"ERROR: output manifest verification failed: {token}")
if EXPECTED_PACKAGE in check:
    raise SystemExit("ERROR: old application package remains in manifest")
if 'const-string v6, "VFU"' not in main_ui.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: main-screen app title verification failed")
if 'const-string v0, "v3.2.c"' not in update_manager.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: short version label verification failed")
if 'const-string v0, "v2.2.0"' in update_manager.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: old short version label remains")

print("STAGE1_PATCH_OK")
print(f"package={OUTPUT_PACKAGE}")
print("app_label=VFU")
print("version_code=320")
print("version_name=3.2.0")
print("main_screen_title=VFU")
print("visible_short_version=v3.2.c")
print(f"app_name_resources_updated={updated_labels}")
