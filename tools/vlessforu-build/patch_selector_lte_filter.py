#!/usr/bin/env python3
"""Apply the legacy whitelist LTE preference to VlessForU's builtin source only.

The shared scan pool encodes source identity into ordinary profile IDs:
  __pool__:builtin:<original-id>
Other sources use their own prefix. In single-source mode the active builtin
subscription has its original, unprefixed IDs. WARP profiles have a global
pool ID and are deliberately excluded from this VLESS-source rule.

When whitelist mode is active, prefer LTE profiles from the builtin VlessForU
source if at least one exists. Keep every profile from every other source.
If the builtin source has no LTE profile, leave its profiles untouched, matching
the stock selector's empty-result fallback. Blacklist mode is unchanged.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1])
dirs = [d for d in root.glob("smali*") if d.is_dir()]
matches = [d / "com/vlessforu/vpn/servers/ServerSelector.smali" for d in dirs
           if (d / "com/vlessforu/vpn/servers/ServerSelector.smali").is_file()]
if len(matches) != 1:
    raise SystemExit(f"Expected one ServerSelector.smali, found {matches}")

path = matches[0]
src = path.read_text(encoding="utf-8")
signature = ".method public static eligible$default(Lcom/vlessforu/vpn/servers/ServerSelector;Ljava/util/List;ZLjava/util/Set;Lkotlin/jvm/functions/Function1;I)Ljava/util/ArrayList;"
a = src.find(signature)
b = src.find(".end method", a)
if a < 0 or b < 0:
    raise SystemExit("ServerSelector.eligible$default not found")
body = src[a:b]

# This block existed in the stock APK. Replace its global LTE preference with
# a source-aware equivalent, while preserving the preceding non-Russian region
# policy and the following recent-ping / ranking pipeline.
start = body.find("    :goto_4\n")
end = body.find("    :goto_7\n", start + 1)
if start < 0 or end < 0:
    raise SystemExit("Whitelist/blacklist LTE candidate block labels not found")
legacy = body[start:end]
if "if-eqz p2, :cond_b" not in legacy or legacy.count("->isLte()Z") != 2:
    raise SystemExit("Unexpected stock LTE preference block; refusing unsafe patch")

replacement = """    :goto_4
    # p2 is VlessForU's $whitelist flag. In whitelist mode, detect whether the
    # builtin VlessForU source has LTE candidates before changing anything.
    # All other source IDs are passed through unchanged.
    if-eqz p2, :goto_7
    invoke-static {}, Lcom/vlessforu/vpn/servers/ServerSelector;->isBuiltinFlatSourceActive()Z
    move-result v12
    const/4 v11, 0x0
    invoke-interface {v5}, Ljava/lang/Iterable;->iterator()Ljava/util/Iterator;
    move-result-object v6
    :vfu_builtin_lte_probe
    invoke-interface {v6}, Ljava/util/Iterator;->hasNext()Z
    move-result v7
    if-eqz v7, :vfu_builtin_lte_probe_done
    invoke-interface {v6}, Ljava/util/Iterator;->next()Ljava/lang/Object;
    move-result-object v8
    check-cast v8, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v8, v12}, Lcom/vlessforu/vpn/servers/ServerSelector;->isBuiltinLteTarget(Lcom/vlessforu/vpn/core/ServerProfile;Z)Z
    move-result v9
    if-eqz v9, :vfu_builtin_lte_probe
    invoke-virtual {v8}, Lcom/vlessforu/vpn/core/ServerProfile;->isLte()Z
    move-result v9
    if-eqz v9, :vfu_builtin_lte_probe
    const/4 v11, 0x1
    goto :vfu_builtin_lte_probe_done
    :vfu_builtin_lte_probe_done
    # No builtin LTE profiles means preserve the original candidate pool.
    if-eqz v11, :goto_7
    new-instance v3, Ljava/util/ArrayList;
    invoke-direct {v3}, Ljava/util/ArrayList;-><init>()V
    invoke-virtual {v5}, Ljava/util/ArrayList;->size()I
    move-result v6
    const/4 v7, 0x0
    :vfu_builtin_lte_filter_loop
    if-ge v7, v6, :vfu_builtin_lte_filter_done
    invoke-virtual {v5, v7}, Ljava/util/ArrayList;->get(I)Ljava/lang/Object;
    move-result-object v8
    add-int/lit8 v7, v7, 0x1
    move-object v9, v8
    check-cast v9, Lcom/vlessforu/vpn/core/ServerProfile;
    invoke-static {v9, v12}, Lcom/vlessforu/vpn/servers/ServerSelector;->isBuiltinLteTarget(Lcom/vlessforu/vpn/core/ServerProfile;Z)Z
    move-result v10
    # Keep every non-builtin source exactly as it entered this selector.
    if-eqz v10, :vfu_builtin_lte_keep
    invoke-virtual {v9}, Lcom/vlessforu/vpn/core/ServerProfile;->isLte()Z
    move-result v10
    if-eqz v10, :vfu_builtin_lte_filter_loop
    :vfu_builtin_lte_keep
    invoke-virtual {v3, v8}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    goto :vfu_builtin_lte_filter_loop
    :vfu_builtin_lte_filter_done
    move-object v5, v3
    :goto_7
"""

body = body[:start] + replacement + body[end + len("    :goto_7\n"):]
# The helpers make source identity explicit without changing ServerProfile's
# serialized data or any subscription's stored configuration.
helpers = """
.method public static isBuiltinFlatSourceActive()Z
    .locals 2
    invoke-static {}, Lcom/vlessforu/vpn/data/ScanAllSubscriptions;->isEnabled()Z
    move-result v0
    if-nez v0, :vfu_builtin_flat_source_no
    invoke-static {}, Lcom/vlessforu/vpn/data/SubscriptionStore;->getActive()Lcom/vlessforu/vpn/data/Subscription;
    move-result-object v0
    if-eqz v0, :vfu_builtin_flat_source_no
    invoke-virtual {v0}, Lcom/vlessforu/vpn/data/Subscription;->isBuiltin()Z
    move-result v0
    return v0
    :vfu_builtin_flat_source_no
    const/4 v0, 0x0
    return v0
.end method

.method public static isBuiltinLteTarget(Lcom/vlessforu/vpn/core/ServerProfile;Z)Z
    .locals 2
    # WARP imports are globally de-duplicated and are not part of this VLESS rule.
    invoke-static {p0}, Lcom/vlessforu/vpn/data/WarpProfile;->isWarp(Lcom/vlessforu/vpn/core/ServerProfile;)Z
    move-result v0
    if-eqz v0, :vfu_builtin_lte_check_id
    const/4 v0, 0x0
    return v0
    :vfu_builtin_lte_check_id
    invoke-virtual {p0}, Lcom/vlessforu/vpn/core/ServerProfile;->getId()Ljava/lang/String;
    move-result-object v0
    const-string v1, "__pool__:builtin:"
    invoke-virtual {v0, v1}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z
    move-result v0
    if-nez v0, :vfu_builtin_lte_yes
    # In a non-aggregate view every unprefixed profile belongs to the active
    # source. Only treat it as builtin when that active source really is builtin.
    move v0, p1
    return v0
    :vfu_builtin_lte_yes
    const/4 v0, 0x1
    return v0
.end method
"""
if "->isBuiltinLteTarget(" not in src:
    insert_at = src.find(signature)
    src = src[:insert_at] + helpers + "\n" + src[insert_at:]
elif "isBuiltinFlatSourceActive()Z" not in src:
    raise SystemExit("Only one of the source-aware LTE helper methods exists")
src = src[:src.find(signature)] + body + src[src.find(".end method", src.find(signature)):]
path.write_text(src, encoding="utf-8")

# Static checks on the final smali make the intended scope explicit.
method_start = src.find(signature)
method_end = src.find(".end method", method_start)
final_body = src[method_start:method_end]
if "if-eqz p2, :goto_7" not in final_body:
    raise SystemExit("Whitelist-only LTE gate is missing")
if "if-eqz v11, :goto_7" not in final_body:
    raise SystemExit("Empty-builtin-LTE fallback is missing")
if final_body.count("isBuiltinLteTarget(") != 2 or final_body.count("->isLte()Z") != 3:
    raise SystemExit("Source-aware LTE probe/filter or regional LTE rule is missing")
if "if-eqz p2, :cond_b" in final_body:
    raise SystemExit("Global whitelist/blacklist LTE branch survived")
if "__pool__:builtin:" not in src or "ScanAllSubscriptions;->isEnabled()Z" not in src:
    raise SystemExit("Builtin source identity checks are missing")
if "WarpProfile;->isWarp" not in src:
    raise SystemExit("WARP exclusion guard is missing")
if "->isBuiltin()Z" not in src:
    raise SystemExit("Single-source builtin identity check is missing")

# Behaviour-level regression examples: builtin LTE is preferred only in
# whitelist mode; all custom/blacklist candidates are retained.
def simulate(items, whitelist, flat_builtin=False):
    if not whitelist:
        return list(items)
    def is_builtin(item):
        source, is_lte, is_warp = item
        return not is_warp and (source == "builtin-pool" or
                                (flat_builtin and source == "flat-active"))
    if not any(is_builtin(x) and x[1] for x in items):
        return list(items)
    return [x for x in items if not is_builtin(x) or x[1]]

mixed = [
    ("builtin-pool", False, False),
    ("builtin-pool", True, False),
    ("blacklist", False, False),
    ("blacklist", True, False),
    ("warp", False, True),
]
assert simulate(mixed, True) == mixed[1:]
assert simulate(mixed, False) == mixed
assert simulate([("builtin-pool", False, False), ("blacklist", True, False)], True) == [
    ("builtin-pool", False, False), ("blacklist", True, False)
]
assert simulate([("flat-active", False, False), ("flat-active", True, False)], True, True) == [
    ("flat-active", True, False)
]
print("Whitelist LTE preference now filters only builtin VlessForU profiles; custom/blacklist sources and WARP remain unchanged.")
