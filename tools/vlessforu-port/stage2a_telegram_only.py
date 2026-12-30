#!/usr/bin/env python3
"""Stage 2A: Telegram promotional UI removal only, based on pinned VlessForU 2.2.0."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(HERE / "stage1_identity.py"), str(ROOT)], check=True)

removed = {"TelegramChannelButton": 0, "TelegramPromoDialog": 0}
for smali_dir in sorted(ROOT.glob("smali*")):
    if not smali_dir.is_dir():
        continue
    for path in smali_dir.rglob("*.smali"):
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        out, changed = [], False
        for line in lines:
            if "invoke-static" in line and "->TelegramChannelButton(" in line:
                removed["TelegramChannelButton"] += 1
                changed = True
                continue
            if "invoke-static" in line and "->TelegramPromoDialog(" in line:
                removed["TelegramPromoDialog"] += 1
                changed = True
                continue
            out.append(line)
        if changed:
            path.write_text("".join(out), encoding="utf-8")
if removed != {"TelegramChannelButton": 2, "TelegramPromoDialog": 3}:
    raise SystemExit(f"ERROR: Telegram promo anchors changed; removed={removed}")

remaining = []
for smali_dir in sorted(ROOT.glob("smali*")):
    if smali_dir.is_dir():
        for path in smali_dir.rglob("*.smali"):
            body = path.read_text(encoding="utf-8")
            if "invoke-static" in body and ("->TelegramChannelButton(" in body or "->TelegramPromoDialog(" in body):
                remaining.append(str(path))
if remaining:
    raise SystemExit(f"ERROR: Telegram promo invocation remains: {remaining}")

# This stage must not contain any Yandex fallback/interceptor injection.
for smali_dir in sorted(ROOT.glob("smali*")):
    if smali_dir.is_dir():
        for path in smali_dir.rglob("*.smali"):
            body = path.read_text(encoding="utf-8")
            if "YandexFallback" in body or "YandexTranslateInterceptor" in body:
                raise SystemExit(f"ERROR: Yandex code unexpectedly present in Telegram-only stage: {path}")

print("STAGE2A_TELEGRAM_ONLY_PATCH_OK")
print("telegram_channel_button_calls_removed=2")
print("telegram_promo_dialog_calls_removed=3")
print("yandex_fallback=NOT_INCLUDED")
print("networking_and_subscription_refresh=UNCHANGED")
