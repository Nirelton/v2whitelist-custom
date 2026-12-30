#!/usr/bin/env python3
"""Stage 2 patcher for exact VlessForU 2.2.0: Yandex fallback + Telegram promo removal."""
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

repo_file = ROOT / "smali/com/vlessforu/vpn/data/ServerRepository.smali"
smali = repo_file.read_text(encoding="utf-8")
method_start = ".method public final refreshFromNetwork-yxL6bBk(ZLcom/vlessforu/vpn/data/Subscription;ZZLkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Object;"
if smali.count(method_start) != 1:
    raise SystemExit("ERROR: expected one refreshFromNetwork-yxL6bBk method")
start = smali.index(method_start)
end = smali.index(".end method", start) + len(".end method")
method = smali[start:end]
if method.count(".locals 17") != 1:
    raise SystemExit("ERROR: refreshFromNetwork local-register anchor mismatch")
route_anchor = "    filled-new-array {v6, v7}, [Lkotlin/Pair;"
route_patch = """    const-string v8, "yandex-fallback"

    invoke-static {}, Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;->createClient()Lokhttp3/OkHttpClient;

    move-result-object v9

    new-instance v4, Lkotlin/Pair;

    invoke-direct {v4, v8, v9}, Lkotlin/Pair;-><init>(Ljava/lang/Object;Ljava/lang/Object;)V

    const/4 v8, 0x4

    const/4 v9, 0x3

    filled-new-array {v6, v7, v4}, [Lkotlin/Pair;"""
if method.count(route_anchor) != 1:
    raise SystemExit("ERROR: expected one direct/tunnel route-list anchor")
method = method.replace(route_anchor, route_patch, 1)
repo_file.write_text(smali[:start] + method + smali[end:], encoding="utf-8")

view_model = ROOT / "smali/com/vlessforu/vpn/ui/MainViewModel.smali"
vm = view_model.read_text(encoding="utf-8")
vm_anchor = "    invoke-direct/range {p0 .. p1}, Landroidx/lifecycle/AndroidViewModel;-><init>(Landroid/app/Application;)V"
if vm.count(vm_anchor) != 1:
    raise SystemExit("ERROR: MainViewModel constructor anchor mismatch")
vm = vm.replace(vm_anchor, vm_anchor + "\n\n    move-object/from16 v1, p1\n\n    invoke-static {v1}, Lcom/vlessforu/vpn/net/YandexFallback;->setApplicationContext(Landroid/content/Context;)V", 1)
view_model.write_text(vm, encoding="utf-8")

activity = ROOT / "smali/com/vlessforu/vpn/ui/MainActivity.smali"
act = activity.read_text(encoding="utf-8")
create_anchor = "    invoke-super {p0, p1}, Landroidx/activity/ComponentActivity;->onCreate(Landroid/os/Bundle;)V"
resume_anchor = "    invoke-super {p0}, Landroid/app/Activity;->onResume()V"
if act.count(create_anchor) != 1 or act.count(resume_anchor) != 1:
    raise SystemExit("ERROR: MainActivity lifecycle anchors mismatch")
attach = "\n\n    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->attachActivity(Landroid/app/Activity;)V"
act = act.replace(create_anchor, create_anchor + attach, 1)
act = act.replace(resume_anchor, "    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->attachActivity(Landroid/app/Activity;)V\n\n" + resume_anchor, 1)
if ".method public final onPause()V" in act:
    raise SystemExit("ERROR: unexpected existing onPause method")
on_pause = """
.method public final onPause()V
    .locals 0

    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->detachActivity(Landroid/app/Activity;)V

    invoke-super {p0}, Landroid/app/Activity;->onPause()V

    return-void
.end method
"""
if not act.endswith("\n"):
    act += "\n"
act += on_pause
activity.write_text(act, encoding="utf-8")

remaining = []
for smali_dir in sorted(ROOT.glob("smali*")):
    if smali_dir.is_dir():
        for path in smali_dir.rglob("*.smali"):
            body = path.read_text(encoding="utf-8")
            if "invoke-static" in body and ("->TelegramChannelButton(" in body or "->TelegramPromoDialog(" in body):
                remaining.append(str(path))
if remaining:
    raise SystemExit(f"ERROR: Telegram promo invocation remains: {remaining}")
if "Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;->createClient()Lokhttp3/OkHttpClient;" not in repo_file.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: Yandex fallback route not inserted")
if "YandexFallback;->setApplicationContext" not in vm or act.count("YandexFallback;->attachActivity") != 2 or "YandexFallback;->detachActivity" not in act:
    raise SystemExit("ERROR: Yandex Activity/context bridge verification failed")

print("STAGE2_PATCH_OK")
print("stage1_identity=VFU/v3.2.c; versionName=3.2.0; package=com.vlessforu.vpn.custom")
print(f"telegram_channel_button_calls_removed={removed['TelegramChannelButton']}")
print(f"telegram_promo_dialog_calls_removed={removed['TelegramPromoDialog']}")
print("refresh_routes=tunnel,direct,yandex-fallback")
print("yandex_fallback=translator_fetch_with_html_extraction_and_smartcaptcha_webview")
print("telegram_import_and_nonpromo_functions=preserved")

# Stage 2 patcher checkpoint: signing key is retained in the test artifact for Stage 3 continuity.
