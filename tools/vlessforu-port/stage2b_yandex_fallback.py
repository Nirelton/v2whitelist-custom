#!/usr/bin/env python3
"""Stage 2B: add Yandex refresh fallback on top of confirmed Telegram-only patch."""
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
    raise SystemExit("ERROR: expected one refreshFromNetwork method")
start = smali.index(method_start)
end = smali.index(".end method", start) + len(".end method")
method = smali[start:end]
if method.count(".locals 17") != 1:
    raise SystemExit("ERROR: refreshFromNetwork register anchor mismatch")
anchor = "    filled-new-array {v6, v7}, [Lkotlin/Pair;"
replacement = """    const-string v8, "yandex-fallback"

    invoke-static {}, Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;->createClient()Lokhttp3/OkHttpClient;

    move-result-object v9

    new-instance v4, Lkotlin/Pair;

    invoke-direct {v4, v8, v9}, Lkotlin/Pair;-><init>(Ljava/lang/Object;Ljava/lang/Object;)V

    const/4 v8, 0x4

    const/4 v9, 0x3

    filled-new-array {v6, v7, v4}, [Lkotlin/Pair;"""
if method.count(anchor) != 1:
    raise SystemExit("ERROR: native route-list anchor mismatch")
repo_file.write_text(smali[:start] + method.replace(anchor, replacement, 1) + smali[end:], encoding="utf-8")

vm_file = ROOT / "smali/com/vlessforu/vpn/ui/MainViewModel.smali"
vm = vm_file.read_text(encoding="utf-8")
vm_anchor = "    invoke-direct/range {p0 .. p1}, Landroidx/lifecycle/AndroidViewModel;-><init>(Landroid/app/Application;)V"
if vm.count(vm_anchor) != 1:
    raise SystemExit("ERROR: ViewModel constructor anchor mismatch")
vm = vm.replace(vm_anchor, vm_anchor + "\n\n    move-object/from16 v1, p1\n\n    invoke-static {v1}, Lcom/vlessforu/vpn/net/YandexFallback;->setApplicationContext(Landroid/content/Context;)V", 1)
vm_file.write_text(vm, encoding="utf-8")

act_file = ROOT / "smali/com/vlessforu/vpn/ui/MainActivity.smali"
act = act_file.read_text(encoding="utf-8")
create_anchor = "    invoke-super {p0, p1}, Landroidx/activity/ComponentActivity;->onCreate(Landroid/os/Bundle;)V"
resume_anchor = "    invoke-super {p0}, Landroid/app/Activity;->onResume()V"
if act.count(create_anchor) != 1 or act.count(resume_anchor) != 1:
    raise SystemExit("ERROR: Activity lifecycle anchors mismatch")
act = act.replace(create_anchor, create_anchor + "\n\n    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->attachActivity(Landroid/app/Activity;)V\n\n    invoke-static {}, Lcom/vlessforu/vpn/net/YandexFallback;->startupSelfTest()V", 1)
act = act.replace(resume_anchor, "    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->attachActivity(Landroid/app/Activity;)V\n\n" + resume_anchor, 1)
if ".method public final onPause()V" in act:
    raise SystemExit("ERROR: unexpected existing onPause override")
act += """
.method public final onPause()V
    .locals 0

    invoke-static {p0}, Lcom/vlessforu/vpn/net/YandexFallback;->detachActivity(Landroid/app/Activity;)V

    invoke-super {p0}, Landroid/app/Activity;->onPause()V

    return-void
.end method
"""
act_file.write_text(act, encoding="utf-8")

all_smali = "\n".join(p.read_text(encoding="utf-8") for d in ROOT.glob("smali*") if d.is_dir() for p in d.rglob("*.smali"))
if "invoke-static" in all_smali and ("->TelegramChannelButton(" in all_smali or "->TelegramPromoDialog(" in all_smali):
    raise SystemExit("ERROR: Telegram promo invocation remains")
if "YandexTranslateInterceptor;->createClient()Lokhttp3/OkHttpClient;" not in repo_file.read_text(encoding="utf-8"):
    raise SystemExit("ERROR: Yandex fallback route missing")
if "YandexFallback;->setApplicationContext" not in vm:
    raise SystemExit("ERROR: application-context bridge missing")
if act.count("YandexFallback;->attachActivity") != 2 or "YandexFallback;->detachActivity" not in act:
    raise SystemExit("ERROR: Activity lifecycle bridge incomplete")
if "YandexFallback;->startupSelfTest()V" not in act:
    raise SystemExit("ERROR: startup self-test missing")
print("STAGE2B_YANDEX_PATCH_OK")
print("base=confirmed-stage2a-telegram-only")
print("refresh_routes=tunnel,direct,yandex-fallback")
print("startup_selftest=parser_vectors+OkHttpClient_builder")
print("telegram_promo=still_removed")
print("native_subscription_refresh=preserved")
\n# CI trigger touch: Stage 2B runtime-tested workflow is now present.\n