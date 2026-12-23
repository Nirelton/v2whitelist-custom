#!/usr/bin/env python3
"""Add a sequential refresh-all action using VlessForU's existing coroutine refresh pipeline."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def get(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected file: " + str(p))
    return p, p.read_text(encoding="utf-8")

def put(p, s):
    p.write_text(s, encoding="utf-8")

p = smali / "com/vlessforu/vpn/ui/RefreshAllSubscriptions.smali"
p.parent.mkdir(parents=True, exist_ok=True)
put(p, r""".class public final Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;
.super Lkotlin/coroutines/jvm/internal/SuspendLambda;
.implements Lkotlin/jvm/functions/Function2;
.field private final viewModel:Lcom/vlessforu/vpn/ui/MainViewModel;
.field private iterator:Ljava/util/Iterator;
.field public label:I;
.method public constructor <init>(Lcom/vlessforu/vpn/ui/MainViewModel;Lkotlin/coroutines/Continuation;)V
 .locals 1
 iput-object p1, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->viewModel:Lcom/vlessforu/vpn/ui/MainViewModel;
 const/4 v0, 0x2
 invoke-direct {p0, v0, p2}, Lkotlin/coroutines/jvm/internal/SuspendLambda;-><init>(ILkotlin/coroutines/Continuation;)V
 return-void
.end method
.method public final create(Ljava/lang/Object;Lkotlin/coroutines/Continuation;)Lkotlin/coroutines/Continuation;
 .locals 2
 new-instance v0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;
 iget-object v1, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->viewModel:Lcom/vlessforu/vpn/ui/MainViewModel;
 invoke-direct {v0, v1, p2}, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;-><init>(Lcom/vlessforu/vpn/ui/MainViewModel;Lkotlin/coroutines/Continuation;)V
 return-object v0
.end method
.method public final invoke(Ljava/lang/Object;Ljava/lang/Object;)Ljava/lang/Object;
 .locals 1
 check-cast p2, Lkotlin/coroutines/Continuation;
 invoke-virtual {p0, p1, p2}, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->create(Ljava/lang/Object;Lkotlin/coroutines/Continuation;)Lkotlin/coroutines/Continuation;
 move-result-object v0
 check-cast v0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;
 sget-object p1, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 invoke-virtual {v0, p1}, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;
 move-result-object p1
 return-object p1
.end method
.method public final invokeSuspend(Ljava/lang/Object;)Ljava/lang/Object;
 .locals 10
 :try_start
 iget v0, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->label:I
 if-eqz v0, :start_refresh_all
 const/4 v1, 0x1
 if-ne v0, v1, :bad_state
 move-object/from16 v7, p1
 instance-of v8, v7, Lkotlin/Result$Failure;
 if-eqz v8, :refresh_all_loop
 iget-object v8, v7, Lkotlin/Result$Failure;->exception:Ljava/lang/Throwable;
 instance-of v9, v8, Ljava/util/concurrent/CancellationException;
 if-eqz v9, :refresh_all_loop
 throw v8
 :start_refresh_all
 move-object/from16 v7, p1
 invoke-static {v7}, Lkotlin/ResultKt;->throwOnFailure(Ljava/lang/Object;)V
 sget-object v0, Lcom/vlessforu/vpn/data/SubscriptionStore;->_subscriptions:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v0
 check-cast v0, Ljava/util/List;
 invoke-interface {v0}, Ljava/util/List;->iterator()Ljava/util/Iterator;
 move-result-object v0
 iput-object v0, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->iterator:Ljava/util/Iterator;
 :refresh_all_loop
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->iterator:Ljava/util/Iterator;
 invoke-interface {v0}, Ljava/util/Iterator;->hasNext()Z
 move-result v1
 if-eqz v1, :refresh_all_done
 invoke-interface {v0}, Ljava/util/Iterator;->next()Ljava/lang/Object;
 move-result-object v1
 check-cast v1, Lcom/vlessforu/vpn/data/Subscription;
 invoke-virtual {v1}, Lcom/vlessforu/vpn/data/Subscription;->isLocal()Z
 move-result v2
 if-nez v2, :refresh_all_loop
 sget-object v2, Lcom/vlessforu/vpn/data/ServerRepository;->INSTANCE:Lcom/vlessforu/vpn/data/ServerRepository;
 const/4 v3, 0x1
 move-object v4, v1
 const/4 v5, 0x1
 move-object/from16 v6, p0
 iput v3, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->label:I
 invoke-virtual/range {v2 .. v6}, Lcom/vlessforu/vpn/data/ServerRepository;->refreshFromNetwork-BWLJW6A(ZLcom/vlessforu/vpn/data/Subscription;ZLkotlin/coroutines/jvm/internal/ContinuationImpl;)Ljava/lang/Object;
 move-result-object v2
 sget-object v3, Lkotlin/coroutines/intrinsics/CoroutineSingletons;->COROUTINE_SUSPENDED:Lkotlin/coroutines/intrinsics/CoroutineSingletons;
 if-ne v2, v3, :refresh_all_loop
 return-object v3
 :refresh_all_done
 const/4 v0, 0x0
 iput v0, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->label:I
 move-object/from16 v8, p0
 iget-object v8, v8, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->viewModel:Lcom/vlessforu/vpn/ui/MainViewModel;
 iget-object v8, v8, Lcom/vlessforu/vpn/ui/MainViewModel;->_isRefreshing:Lkotlinx/coroutines/flow/StateFlowImpl;
 sget-object v9, Ljava/lang/Boolean;->FALSE:Ljava/lang/Boolean;
 invoke-virtual {v8, v0, v9}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 :try_end
 return-object v0
 :bad_state
 new-instance v0, Ljava/lang/IllegalStateException;
 const-string v1, "call to resume before invoke"
 invoke-direct {v0, v1}, Ljava/lang/IllegalStateException;-><init>(Ljava/lang/String;)V
 throw v0
 :catch_all
 move-exception v0
 move-object/from16 v8, p0
 iget-object v8, v8, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;->viewModel:Lcom/vlessforu/vpn/ui/MainViewModel;
 iget-object v8, v8, Lcom/vlessforu/vpn/ui/MainViewModel;->_isRefreshing:Lkotlinx/coroutines/flow/StateFlowImpl;
 const/4 v7, 0x0
 sget-object v9, Ljava/lang/Boolean;->FALSE:Ljava/lang/Boolean;
 invoke-virtual {v8, v7, v9}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 throw v0
 .catchall {:try_start .. :try_end} :catch_all
.end method
""")

p = smali / "com/vlessforu/vpn/ui/RefreshAllSubscriptionsAction.smali"
p.parent.mkdir(parents=True, exist_ok=True)
put(p, r""".class public final Lcom/vlessforu/vpn/ui/RefreshAllSubscriptionsAction;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function0;
.field private final callback:Lkotlin/jvm/functions/Function1;
.method public constructor <init>(Lkotlin/jvm/functions/Function1;)V
 .locals 0
 iput-object p1, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptionsAction;->callback:Lkotlin/jvm/functions/Function1;
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public invoke()Ljava/lang/Object;
 .locals 2
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptionsAction;->callback:Lkotlin/jvm/functions/Function1;
 const-string v1, "__refresh_all__"
 invoke-interface {v0, v1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
 sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
 return-object v0
.end method
""")

p, s = get("com/vlessforu/vpn/ui/MainViewModel.smali")
if "refreshAllSubscriptions()V" not in s:
    anchor = ".method public final checkForUpdates(Z)V"
    method = """.method public final refreshAllSubscriptions()V
 .locals 5
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/MainViewModel;->_isRefreshing:Lkotlinx/coroutines/flow/StateFlowImpl;
 invoke-virtual {v0}, Lkotlinx/coroutines/flow/StateFlowImpl;->getValue()Ljava/lang/Object;
 move-result-object v0
 check-cast v0, Ljava/lang/Boolean;
 invoke-virtual {v0}, Ljava/lang/Boolean;->booleanValue()Z
 move-result v0
 if-nez v0, :refresh_all_start_done
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/MainViewModel;->pingJob:Lkotlinx/coroutines/StandaloneCoroutine;
 if-eqz v0, :refresh_all_no_ping_job
 const/4 v1, 0x0
 invoke-virtual {v0, v1}, Lkotlinx/coroutines/JobSupport;->cancel(Ljava/util/concurrent/CancellationException;)V
 :refresh_all_no_ping_job
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/MainViewModel;->_isPinging:Lkotlinx/coroutines/flow/StateFlowImpl;
 const/4 v1, 0x0
 sget-object v2, Ljava/lang/Boolean;->FALSE:Ljava/lang/Boolean;
 invoke-virtual {v0, v1, v2}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 iget-object v0, p0, Lcom/vlessforu/vpn/ui/MainViewModel;->_isRefreshing:Lkotlinx/coroutines/flow/StateFlowImpl;
 sget-object v2, Ljava/lang/Boolean;->TRUE:Ljava/lang/Boolean;
 invoke-virtual {v0, v1, v2}, Lkotlinx/coroutines/flow/StateFlowImpl;->updateState(Ljava/lang/Object;Ljava/lang/Object;)Z
 invoke-static {p0}, Landroidx/lifecycle/ViewModelKt;->getViewModelScope(Landroidx/lifecycle/ViewModel;)Landroidx/lifecycle/viewmodel/internal/CloseableCoroutineScope;
 move-result-object v0
 new-instance v3, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;
 invoke-direct {v3, p0, v1}, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptions;-><init>(Lcom/vlessforu/vpn/ui/MainViewModel;Lkotlin/coroutines/Continuation;)V
 const/4 v4, 0x3
 invoke-static {v0, v1, v1, v3, v4}, Lkotlinx/coroutines/AwaitKt;->launch$default(Lkotlinx/coroutines/CoroutineScope;Lkotlin/coroutines/CoroutineContext;Lkotlinx/coroutines/CoroutineStart;Lkotlin/jvm/functions/Function2;I)Lkotlinx/coroutines/StandaloneCoroutine;
 :refresh_all_start_done
 return-void
.end method

"""
    if anchor not in s:
        raise SystemExit("MainViewModel insertion anchor changed")
    put(p, s.replace(anchor, method + anchor, 1))

p, s = get("com/vlessforu/vpn/ui/MainViewModel$$ExternalSyntheticLambda1.smali")
if "__refresh_all__" not in s:
    anchor = "    check-cast v6, Ljava/lang/String;\n\n    .line 353"
    inject = """    check-cast v6, Ljava/lang/String;
    const-string v7, "__refresh_all__"
    invoke-virtual {v6, v7}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v7
    if-eqz v7, :normal_subscription_selection
    invoke-virtual {v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->refreshAllSubscriptions()V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
    :normal_subscription_selection

    .line 353"""
    if anchor not in s:
        raise SystemExit("Subscription selection lambda anchor changed")
    put(p, s.replace(anchor, inject, 1))

p, s = get("com/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0.smali")
if "RefreshAllSubscriptionsAction" not in s:
    anchor = "    const v2, -0x6421a529"
    inject = """    move-object/from16 v24, p0
    iget-object v24, v24, Lcom/vlessforu/vpn/ui/components/SubscriptionsSheetKt$$ExternalSyntheticLambda0;->f$7:Lkotlin/jvm/functions/Function1;
    new-instance v25, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptionsAction;
    move-object/from16 v26, v24
    invoke-direct/range {v25 .. v26}, Lcom/vlessforu/vpn/ui/RefreshAllSubscriptionsAction;-><init>(Lkotlin/jvm/functions/Function1;)V
    const-string v27, "Обновить все подписки"
    const-string v28, "Последовательно, без переключения активной подписки"
    move-object/from16 v29, v25
    const/4 v30, 0x0
    move-object/from16 v31, v12
    const/4 v32, 0x0
    const/4 v33, 0x0
    invoke-static/range {v27 .. v33}, Lcom/vlessforu/vpn/ui/components/ModeBarKt;->NavigationRow(Ljava/lang/String;Ljava/lang/String;Lkotlin/jvm/functions/Function0;ZLandroidx/compose/runtime/GapComposer;II)V

    const v2, -0x6421a529"""
    if anchor not in s:
        raise SystemExit("Subscriptions sheet action insertion anchor changed")
    put(p, s.replace(anchor, inject, 1))

print("Refresh-all action added; sequential, per-subscription, preserves active subscription.")
