#!/usr/bin/env python3
"""Correct the #744 selector labels, mode transition ordering, and shared WHITE pool."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def read(rel):
    p = smali / rel
    if not p.is_file():
        raise SystemExit("FAIL: missing required Smali file: " + rel)
    return p, p.read_text(encoding="utf-8")

def region(src, signature):
    a = src.find(signature)
    b = src.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("FAIL: missing method: " + signature)
    return a, b + len(".end method"), src[a:b + len(".end method")]

def write(p, data):
    p.write_text(data, encoding="utf-8")

# 1) TextKt's FontFamily argument was accidentally populated with the Composer.
# The Composer is already passed in its proper slot (v18); use null for FontFamily.
p, s = read("com/vlessforu/vpn/ui/ModeHitArea.smali")
text_call = "invoke-static/range {v0 .. v21}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk"
if text_call not in s:
    raise SystemExit("FAIL: expected Compose Text call not found")
if "const/4 v7, 0x0\n    invoke-static/range {v0 .. v21}" not in s:
    anchor = "    const v21, 0x1ffbe\n    " + text_call
    if s.count(anchor) != 1:
        raise SystemExit("FAIL: TextKt argument block changed; refusing label patch")
    s = s.replace(anchor, "    const v21, 0x1ffbe\n    const/4 v7, 0x0\n    " + text_call, 1)
# The Function0 handler must occupy the clickable callback slot only.
# v2 is the String argument; leaving the handler in v2 causes VerifyError.
click_anchor = "    move-object v4, v2\n    const/16 v5, 0xf"
click_fixed = "    move-object v4, v2\n    const/4 v2, 0x0\n    const/16 v5, 0xf"
if click_anchor in s:
    if s.count(click_anchor) != 1:
        raise SystemExit("FAIL: clickable argument anchor is ambiguous")
    s = s.replace(click_anchor, click_fixed, 1)
elif click_fixed not in s:
    raise SystemExit("FAIL: clickable String argument is not null; refusing unsafe patch")
write(p, s)
if "const/4 v7, 0x0\n    " + text_call not in s:
    raise SystemExit("FAIL: TextKt FontFamily argument was not cleared")
if click_fixed not in s:
    raise SystemExit("FAIL: clickable String argument was not cleared")

# Compose's changed() result must not overwrite p2 (v20), which is the
# GapComposer parameter. Keep the temporary Boolean/flag in local v16.
changed_block = """    invoke-virtual {v7, v0}, Landroidx/compose/runtime/GapComposer;->changed(Ljava/lang/Object;)Z
    move-result v20
    const/4 v7, 0x0
    const/4 v13, 0x0
    move-object/from16 v18, p2
    const v19, 0x180000
    if-eqz v20, :mode_label_unchanged
    const/16 v20, 0x4
    goto :mode_label_flags
    :mode_label_unchanged
    const/16 v20, 0x2
    :mode_label_flags
    or-int v19, v19, v20
    const/16 v20, 0x0"""
changed_fixed = (changed_block
    .replace("move-result v20", "move-result v16")
    .replace("if-eqz v20", "if-eqz v16")
    .replace("const/16 v20, 0x4", "const/16 v16, 0x4")
    .replace("const/16 v20, 0x2", "const/16 v16, 0x2")
    .replace("or-int v19, v19, v20", "or-int v19, v19, v16")
    .replace("    const/16 v20, 0x0", "    const/16 v16, 0x0\\n    const/16 v20, 0x0"))
if changed_fixed not in s:
    if s.count(changed_block) != 1:
        raise SystemExit("FAIL: ModeHitArea changed-flag register block changed")
    s = s.replace(changed_block, changed_fixed, 1)
if changed_block in s or "move-result v20" in s:
    raise SystemExit("FAIL: ModeHitArea still clobbers the Composer parameter")
if ("move-result v16" not in s or "move-object/from16 v18, p2" not in s
        or "const/16 v16, 0x0" not in s or "const/16 v20, 0x0" not in s):
    raise SystemExit("FAIL: ModeHitArea Composer/changed/default registers are not preserved")
if s.index("move-object/from16 v18, p2") > s.index("const/16 v20, 0x0"):
    raise SystemExit("FAIL: Composer is not copied before v20 is reused as an integer")
write(p, s)

# 1b) The original ModeBar hid the entire selector whenever the legacy
# BLACK/WHITE boolean was false. Force the four-mode selector branch visible
# in every mode; ModeState is now the source of truth for the selected segment.
p, bar = read("com/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0.smali")
legacy_gate = "iget-boolean v5, p0, Lcom/vlessforu/vpn/ui/components/ModeBarKt$$ExternalSyntheticLambda0;->f$0:Z"
forced_gate = legacy_gate + "\n    const/4 v5, 0x1"
if forced_gate not in bar:
    if bar.count(legacy_gate) != 1:
        raise SystemExit("FAIL: ModeBar visibility gate changed; refusing unsafe patch")
    bar = bar.replace(legacy_gate, forced_gate, 1)
write(p, bar)
if forced_gate not in bar:
    raise SystemExit("FAIL: four-mode selector is still gated by legacy WHITE state")

# 2) Mode changes must apply the legacy BLACK/WHITE callback first, then rebuild
# the exact shared pool and reconnect. The old code rebuilt before callback and
# only reconnected when the state was CONNECTING, not when already CONNECTED.
p, s = read("com/vlessforu/vpn/data/ModeState.smali")
sig = ".method public static applyLegacyMode(Z)V"
a, b, old = region(s, sig)
legacy = """.method public static applyLegacyMode(Z)V
    .locals 3
    # Rebuild the filtered pool before the original callback. The callback
    # itself restarts VpnService when already connected; do not reconnect twice.
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    sget-object v0, Lcom/vlessforu/vpn/data/ModeState;->originalCallback:Lkotlin/jvm/functions/Function1;
    if-eqz v0, :legacy_done
    invoke-static {p0}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v1
    invoke-interface {v0, v1}, Lkotlin/jvm/functions/Function1;->invoke(Ljava/lang/Object;)Ljava/lang/Object;
    :legacy_done
    return-void
.end method"""
s = s[:a] + legacy + s[b:]
write(p, s)
if "invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V" not in legacy:
    raise SystemExit("FAIL: BLACK/WHITE pool rebuild missing")
if legacy.index("ServerRepository;->rebuildScanPool()V") > legacy.index("originalCallback"):
    raise SystemExit("FAIL: BLACK/WHITE pool is rebuilt after the reconnect callback")
if "ModeState;->reconnectIfConnected()V" in legacy:
    raise SystemExit("FAIL: duplicate BLACK/WHITE reconnect remains")

# 3) AUTO and WARP also rebuild after their mode stores have been updated.
# BLACK/WHITE are handled by applyLegacyMode above, after the original callback.
sig = ".method public static applyMode(I)V"
a, b, old = region(s, sig)
mode = """.method public static applyMode(I)V
    .locals 3
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->getMode()I
    move-result v2
    if-eq p0, v2, :mode_apply_done
    packed-switch p0, :mode_apply_switch
    const/4 p0, 0x3
    goto :mode_apply_auto

    :mode_apply_warp
    invoke-static {}, Lcom/vlessforu/vpn/data/WarpProfile;->hasAny()Z
    move-result v2
    if-eqz v2, :mode_apply_done
    const-string v0, "warp"
    const/4 v1, 0x1
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    goto :mode_apply_commit

    :mode_apply_black
    const-string v0, "blacklist"
    const/4 v1, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
    goto :mode_apply_commit

    :mode_apply_white
    const-string v0, "whitelist"
    const/4 v1, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V
    goto :mode_apply_commit

    :mode_apply_auto
    const-string v0, "auto"
    const/4 v1, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/SubscriptionFilterStore;->setMode(Ljava/lang/String;)V
    invoke-static {}, Lcom/vlessforu/vpn/net/NetworkProbe;->clearManualOverride()V

    :mode_apply_commit
    invoke-static {v1}, Lcom/vlessforu/vpn/data/WarpMode;->setEnabled(Z)V
    invoke-static {p0}, Lcom/vlessforu/vpn/data/ModeState;->setMode(I)V

    const/4 v2, 0x1
    if-ne p0, v2, :mode_apply_check_white
    const/4 v0, 0x0
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyLegacyMode(Z)V
    return-void

    :mode_apply_check_white
    const/4 v2, 0x2
    if-ne p0, v2, :mode_apply_other
    const/4 v0, 0x1
    invoke-static {v0}, Lcom/vlessforu/vpn/data/ModeState;->applyLegacyMode(Z)V
    return-void

    :mode_apply_other
    invoke-static {}, Lcom/vlessforu/vpn/data/ServerRepository;->rebuildScanPool()V
    invoke-static {}, Lcom/vlessforu/vpn/data/ModeState;->reconnectIfConnected()V
    :mode_apply_done
    return-void

    :mode_apply_switch
    .packed-switch 0x0
        :mode_apply_warp
        :mode_apply_black
        :mode_apply_white
        :mode_apply_auto
    .end packed-switch
.end method"""
s = s[:a] + mode + s[b:]
write(p, s)

# 4) Fail closed on the exact behavior requested, not merely on successful assembly.
_, _, mode_check = region(s, sig)
for token in (
    "SubscriptionFilterStore;->setManualMode(Ljava/lang/String;)V",
    "WarpProfile;->hasAny()Z",
    "ServerRepository;->rebuildScanPool()V",
    "ModeState;->reconnectIfConnected()V",
    "NetworkProbe;->clearManualOverride()V",
):
    if token not in mode_check and token not in legacy:
        raise SystemExit("FAIL: mode transition invariant missing: " + token)
_, _, legacy_check = region(s, ".method public static applyLegacyMode(Z)V")
if "rebuildScanPool()V" not in legacy_check or "originalCallback" not in legacy_check or "reconnectIfConnected()V" in legacy_check:
    raise SystemExit("FAIL: BLACK/WHITE must rebuild before the single native reconnect callback")
if "ModeState;->reconnectIfConnected()V" not in mode_check:
    raise SystemExit("FAIL: AUTO/WARP reconnect path missing")
print("PASS: Compose labels and click arguments are valid; BLACK/WHITE rebuild before the native single-reconnect callback; AUTO/WARP rebuild and reconnect after state commit.")
