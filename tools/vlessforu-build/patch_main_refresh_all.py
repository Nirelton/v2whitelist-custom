#!/usr/bin/env python3
"""Keep the first-run WelcomeDialog refresh on its own built-in subscription flow.

The WelcomeDialog callback is consumed by MainViewModel$refreshSubscription$1:
that coroutine owns _welcomeSubUpdated and _welcomeUpdateError, which the dialog
uses to show completion, errors, and the restart prompt. Redirecting this callback
to refreshAllSubscriptions() silently bypasses those UI state transitions.

The separate "Обновить все подписки" action in the subscriptions sheet remains
wired to refreshAllSubscriptions() by patch_refresh_all.py.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
matches = [
    p for d in root.glob("smali*")
    for p in d.rglob("MainActivityKt$$ExternalSyntheticLambda25.smali")
]
if len(matches) != 1:
    raise SystemExit(f"Expected one WelcomeDialog refresh callback, found {matches}")

p = matches[0]
src = p.read_text(encoding="utf-8")
sig = ".method public final invoke()Ljava/lang/Object;"
a = src.find(sig)
b = src.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("WelcomeDialog refresh callback method missing")

body = src[a:b]
active_refresh = """    const/4 v0, 0x0

    .line 16
    const/4 v1, 0x3

    .line 17
    invoke-static {p0, v0, v1}, Lcom/vlessforu/vpn/ui/MainViewModel;->refreshSubscription$default(Lcom/vlessforu/vpn/ui/MainViewModel;Lkotlin/jvm/functions/Function1;I)V"""
if body.count(active_refresh) != 1:
    raise SystemExit(
        "Expected exactly one original WelcomeDialog refreshSubscription callback; "
        "refusing to alter a different callback"
    )
if "refreshAllSubscriptions()V" in body:
    raise SystemExit("WelcomeDialog callback was already redirected to refresh-all")
if "refreshSubscription$default" not in body:
    raise SystemExit("WelcomeDialog no longer calls its original refresh flow")

# Deliberately leave the callback unchanged. patch_welcome_refresh_builtin.py
# routes the coroutine to SubscriptionStore.builtin() and preserves its UI state.
print(
    "Verified: WelcomeDialog retains refreshSubscription(); "
    "the built-in feed is selected by patch_welcome_refresh_builtin.py. "
    "Refresh-all remains a separate subscriptions-sheet action."
)
