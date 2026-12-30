#!/usr/bin/env python3
"""Stage 2B: add Yandex refresh fallback on top of the user-confirmed Telegram-only patch."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(HERE / "stage2a_telegram_only.py"), str(ROOT)], check=True)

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

# Run a cheap, fail-safe runtime/linkage and parser self-test on app launch.
# It logs success/failure but never blocks startup if Yandex APIs are unavailable.
selftest_anchor = "    invoke-super {p0, p1}, Landroidx/activity/ComponentActivity;->onCreate(Landroid/os/Bundle;)V"
if act.count("YandexFallback;->startupSelfTest()V"):
    raise SystemExit("ERROR: duplicate Yandex startup self-test injection")
act = act.replace(selftest_anchor, selftest_anchor + "\n\n    invoke-static {}, Lcom/vlessforu/vpn/net/YandexFallback;->startupSelfTest()V", 1)
activity.write_text(act, encoding="utf-8")

# Fail closed: only expected promo callsites removed, only expected Yandex hooks inserted.
all_smali = "\n".join(p.read_text(encoding="utf-8") for d in ROOT.glob("smali*") if d.is_dir() for p in d.rglob("*.smali"))
if "TelegramChannelButton(" in all_smali or "TelegramPromoDialog(" in all_smali:
    raise SystemExit("ERROR: Telegram promo call remains")
if "YandexTranslateInterceptor;->createClient()Lokhttp3/OkHttpClient;" not in repo_file.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: Yandex fallback route not inserted")
if "YandexFallback;->setApplicationContext" not in vm:
    raise SystemExit("ERROR: Yandex application-context bridge missing")
if act.count("YandexFallback;->attachActivity") != 2 or "YandexFallback;->detachActivity" not in act:
    raise SystemExit("ERROR: Yandex Activity lifecycle bridge incomplete")
if "YandexFallback;->startupSelfTest()V" not in act:
    raise SystemExit("ERROR: startup self-test not inserted")

print("STAGE2B_YANDEX_PATCH_OK")
print("base=confirmed-stage2a-telegram-only")
print("refresh_routes=tunnel,direct,yandex-fallback")
print("startup_selftest=parser_vectors+OkHttpClient_builder")
print("telegram_promo=still_removed")
print("native_subscription_refresh=preserved")
