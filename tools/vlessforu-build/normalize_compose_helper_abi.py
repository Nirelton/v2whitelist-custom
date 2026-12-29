#!/usr/bin/env python3
"""Normalize the separately compiled helper to the APK's optimized Compose ABI."""
from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
files = list(root.rglob("*.smali"))
if not files:
    raise SystemExit("FAIL: helper smali directory is empty")

changed = 0
normalized_should_execute = 0
normalized_empty_sentinel = 0
normalized_composite_hash = 0
normalized_invalid_applier = 0
normalized_local_map = 0
normalized_modifier_materialize = 0
normalized_node_constructor = 0
normalized_applier_guard = 0
normalized_inserting_field = 0
normalized_updater_constructor = 0
normalized_node_setters = 0
normalized_updater_constructor = 0
normalized_updater_constructor = 0
normalized_applier_check = 0
normalized_inserting_field = 0
for path in files:
    source = path.read_text(encoding="utf-8", errors="replace")
    original = source

    # The target APK's optimized Compose ABI exposes GapComposer directly.
    source = source.replace(
        "Landroidx/compose/runtime/Composer;",
        "Landroidx/compose/runtime/GapComposer;"
    )
    source = source.replace(
        "Landroidx/compose/runtime/Composer$Companion;",
        "Landroidx/compose/runtime/GapComposer$Companion;"
    )

    # In this APK GapComposer is a concrete class, while the helper compiler
    # sees the upstream interface ABI. Calls must therefore dispatch virtually.
    source = re.sub(
        r"(?m)^(\s*)invoke-interface(/range)? (\{[^}]+\}, Landroidx/compose/runtime/GapComposer;->)",
        r"\1invoke-virtual\2 \3",
        source
    )

    # The target APK's GapComposer ABI orders shouldExecute arguments as
    # (int, boolean), while the standalone helper compiler emits
    # (boolean, int). Rewrite both the descriptor and register order.
    def normalize_should_execute(match):
        indent, registers = match.group(1), match.group(2)
        regs = [item.strip() for item in registers.split(",")]
        if len(regs) != 3:
            raise SystemExit("FAIL: unexpected shouldExecute register layout")
        return (indent + "invoke-virtual {" + regs[0] + ", " + regs[2] + ", "
                + regs[1] + "}, Landroidx/compose/runtime/GapComposer;"
                + "->shouldExecute(IZ)Z")
    source, should_execute_count = re.subn(
        r"(?m)^(\s*)invoke-virtual \{([^}]+)\}, "
        r"Landroidx/compose/runtime/GapComposer;->shouldExecute\(ZI\)Z$",
        normalize_should_execute,
        source
    )
    normalized_should_execute += should_execute_count

    # The target APK strips the optional ComposablesKt composite-key helper.
    # Its value is metadata for Compose node identity, not application state.
    # Replace the invoke/result pair with a deterministic zero hash.
    helper_lines = source.splitlines()
    normalized_lines = []
    composite_hash_count = 0
    i = 0
    while i < len(helper_lines):
        line = helper_lines[i]
        if "Landroidx/compose/runtime/ComposablesKt;->getCurrentCompositeKeyHashCode" in line:
            j = i + 1
            while j < len(helper_lines) and not helper_lines[j].strip():
                j += 1
            if j >= len(helper_lines):
                raise SystemExit("FAIL: composite-key call has no result instruction")
            result = re.match(r"\s*move-result-wide (v\d+|p\d+)\s*$", helper_lines[j])
            if not result:
                raise SystemExit("FAIL: unexpected composite-key result instruction: " + helper_lines[j])
            normalized_lines.append("    const-wide/16 " + result.group(1) + ", 0x0")
            composite_hash_count += 1
            i = j + 1
            continue
        normalized_lines.append(line)
        i += 1
    source = "\n".join(normalized_lines) + ("\n" if source.endswith("\n") else "")

    normalized_composite_hash += composite_hash_count

    # The target APK strips the ComposablesKt currentCompositeKeyHash facade.
    # This value is tooling/group metadata for the injected selector, not
    # persisted app state. Preserve the call result register with a zero hash.
    key_hash_lines = source.splitlines()
    composite_key_hash_count = 0
    i = 0
    while i < len(key_hash_lines):
        if "Landroidx/compose/runtime/ComposablesKt;->getCurrentCompositeKeyHash(Landroidx/compose/runtime/GapComposer;I)I" not in key_hash_lines[i]:
            i += 1
            continue
        j = i + 1
        while j < len(key_hash_lines) and not key_hash_lines[j].strip():
            j += 1
        if j >= len(key_hash_lines):
            raise SystemExit("FAIL: currentCompositeKeyHash call has no result")
        result = re.match(r"\\s*move-result\\s+(v\\d+|p\\d+)\\s*$", key_hash_lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected currentCompositeKeyHash result: " + key_hash_lines[j])
        key_hash_lines[i] = "    const/16 " + result.group(1) + ", 0x0"
        for k in range(i + 1, j + 1):
            key_hash_lines[k] = ""
        composite_key_hash_count += 1
        i = j + 1
    source = "\\n".join(key_hash_lines) + ("\\n" if source.endswith("\\n") else "")
    normalized_composite_hash += composite_key_hash_count

    # The target GapComposer exposes its current locals through
    # currentCompositionLocalScope(), returning the concrete map subtype.
    local_map_needle = "Landroidx/compose/runtime/GapComposer;->getCurrentCompositionLocalMap()Landroidx/compose/runtime/CompositionLocalMap;"
    local_map_replacement = "Landroidx/compose/runtime/GapComposer;->currentCompositionLocalScope()Landroidx/compose/runtime/internal/PersistentCompositionLocalHashMap;"
    local_map_count = source.count(local_map_needle)
    source = source.replace(local_map_needle, local_map_replacement)
    normalized_local_map += local_map_count

    # Fold getApplier validation, tolerating debug directives between DEX ops.
    lines = source.splitlines()
    applier_fold_count = 0
    i = 0
    while i < len(lines):
        if "->getApplier()Landroidx/compose/runtime/Applier;" not in lines[i]:
            i += 1
            continue
        following = []
        j = i + 1
        while j < len(lines) and len(following) < 3:
            stripped = lines[j].strip()
            if stripped and not stripped.startswith((".", "#")):
                following.append(j)
            j += 1
        if len(following) < 2:
            raise SystemExit("FAIL: truncated GapComposer getApplier sequence")
        result_i, check_i = following[0], following[1]
        result_match = re.match(r"move-result-object\s+(v\d+|p\d+)\s*$", lines[result_i].strip())
        check_match = re.match(r"instance-of\s+(v\d+|p\d+),\s*(v\d+|p\d+),\s*Landroidx/compose/runtime/Applier;\s*$", lines[check_i].strip())
        if not result_match or not check_match:
            raise SystemExit("FAIL: unexpected GapComposer getApplier sequence: " + repr([lines[result_i].strip(), lines[check_i].strip()]))
        if check_match.group(1) != result_match.group(1) or check_match.group(2) != result_match.group(1):
            raise SystemExit("FAIL: GapComposer Applier validation registers do not match")
        indent = re.match(r"^\s*", lines[i]).group(0)
        lines[i] = indent + "const/4 " + result_match.group(1) + ", 0x1"
        lines[result_i] = ""
        lines[check_i] = ""
        applier_fold_count += 1
        i = check_i + 1
    source = "\n".join(lines) + ("\n" if source.endswith("\n") else "")
    normalized_applier_guard += applier_fold_count


    # invalidApplier() only throws on an impossible Applier mismatch. The
    # target strips its ComposablesKt owner; remove the unreachable guard call.
    source, invalid_applier_count = re.subn(
        r"(?m)^\s*invoke-static \{\}, Landroidx/compose/runtime/ComposablesKt;->invalidApplier\(\)V\s*$",
        "",
        source
    )
    normalized_invalid_applier += invalid_applier_count

    # R8 strips GapComposer.Companion and its getEmpty() accessor. Replace
    # the accessor result with the retained Empty sentinel and neutralize the
    # now-unused receiver load.
    source, empty_sentinel_count = re.subn(
        r"(?m)^(\s*)invoke-virtual(?:/range)? \{[^}]+\}, "
        r"Landroidx/compose/runtime/GapComposer\$Companion;->getEmpty\(\)Ljava/lang/Object;\s*\n"
        r"\s*move-result-object (v\d+|p\d+)$",
        lambda m: m.group(1) + "sget-object " + m.group(2) + ", "
        + "Landroidx/compose/runtime/GapComposer$Companion;->Empty:Landroidx/compose/runtime/NeverEqualPolicy;",
        source
    )
    source = re.sub(
        r"(?m)^(\s*)sget-object (v\d+|p\d+), "
        r"Landroidx/compose/runtime/GapComposer;->Companion:Landroidx/compose/runtime/GapComposer\$Companion;$",
        r"\1const/4 \2, 0x0",
        source
    )
    normalized_empty_sentinel += empty_sentinel_count

    # Alignment.Companion is also stripped; the retained singleton lives on
    # Alignment$Companion under R8's $INSTANCE field name.
    source = source.replace(
        "Landroidx/compose/ui/Alignment;->Companion:Landroidx/compose/ui/Alignment$Companion;",
        "Landroidx/compose/ui/Alignment$Companion;->$INSTANCE:Landroidx/compose/ui/Alignment$Companion;"
    )

    # R8 in the target APK strips the companion singleton field name used by
    # an unoptimized library build.
    source = source.replace(
        "Landroidx/compose/ui/Modifier$Companion;->INSTANCE:",
        "Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:"
    )

    # R8 strips Modifier.Companion; use the retained $INSTANCE singleton, matching stock callsites.
    source = source.replace(
        "Landroidx/compose/ui/Modifier;->Companion:Landroidx/compose/ui/Modifier$Companion;",
        "Landroidx/compose/ui/Modifier$Companion;->$$INSTANCE:Landroidx/compose/ui/Modifier$Companion;"
    )

    # The target APK has the ComposedModifierKt outer class stripped.
    # The injected selector only supplies concrete ModifierNodeElements, so
    # materialization is an identity operation for these helper callsites.
    materialize_pattern = re.compile(
        r"(?m)^\s*invoke-static \{([^}]+)\}, "
        r"Landroidx/compose/ui/ComposedModifierKt;->materializeModifier"
        r"\(Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;\)Landroidx/compose/ui/Modifier;\s*\n"
        r"\s*move-result-object (v\d+|p\d+)\s*$"
    )
    def inline_materialize(match):
        regs = [x.strip() for x in match.group(1).split(",")]
        if len(regs) != 2:
            raise SystemExit("FAIL: unexpected materializeModifier register layout")
        return "    move-object " + match.group(2) + ", " + regs[1]
    source, materialize_count = materialize_pattern.subn(inline_materialize, source)
    normalized_modifier_materialize += materialize_count

    # R8 strips ComposeUiNode.Companion.getConstructor(), but retains the
    # exact Constructor singleton used by LayoutNode applier setup.
    constructor_lines = source.splitlines()
    node_constructor_count = 0
    i = 0
    while i < len(constructor_lines):
        if "ComposeUiNode$Companion;->getConstructor()Lkotlin/jvm/functions/Function0;" not in constructor_lines[i]:
            i += 1
            continue
        j = i + 1
        while j < len(constructor_lines) and not constructor_lines[j].strip():
            j += 1
        if j >= len(constructor_lines):
            raise SystemExit("FAIL: ComposeUiNode getConstructor call has no result")
        result = re.match(r"\s*move-result-object\s+(v\d+|p\d+)\s*$", constructor_lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected ComposeUiNode getConstructor result: " + constructor_lines[j])
        constructor_lines[i] = "    sget-object " + result.group(1) + ", Landroidx/compose/ui/node/ComposeUiNode$Companion;->Constructor:Landroidx/compose/ui/node/LayoutNode$Companion$Constructor$1;"
        for k in range(i + 1, j + 1):
            constructor_lines[k] = ""
        node_constructor_count += 1
        i = j + 1
    source = "\n".join(constructor_lines) + ("\n" if source.endswith("\n") else "")
    normalized_node_constructor += node_constructor_count

    # GapComposer.getInserting() is stripped, while its backing boolean
    # field remains public in the target APK. Read the field directly.
    inserting_lines = source.splitlines()
    inserting_count = 0
    i = 0
    while i < len(inserting_lines):
        match = re.search(r"invoke-virtual(?:/range)? \{([^}]+)\}, Landroidx/compose/runtime/GapComposer;->getInserting\(\)Z", inserting_lines[i])
        if not match:
            i += 1
            continue
        receiver_match = re.match(r"(v\d+|p\d+)", match.group(1).strip())
        if not receiver_match:
            raise SystemExit("FAIL: cannot parse GapComposer getInserting receiver register")
        # A one-argument invoke-virtual/range is encoded as {vN .. vN};
        # the field load needs the single receiver register, not the range text.
        receiver = receiver_match.group(1)
        j = i + 1
        while j < len(inserting_lines) and not inserting_lines[j].strip():
            j += 1
        if j >= len(inserting_lines):
            raise SystemExit("FAIL: GapComposer getInserting call has no result")
        result = re.match(r"\s*move-result\s+(v\d+|p\d+)\s*$", inserting_lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected GapComposer getInserting result: " + inserting_lines[j])
        inserting_lines[i] = (
            "    invoke-static/range {" + receiver + " .. " + receiver + "}, "
            "Lcom/vlessforu/vpn/ui/components/ModeSwitchHelperAbi;->"
            "getInserting(Landroidx/compose/runtime/GapComposer;)Z"
        )
        for k in range(i + 1, j + 1):
            inserting_lines[k] = ""
        # The static accessor returns the boolean, so retain its result move.
        inserting_lines[j] = "    move-result " + result.group(1)
        inserting_count += 1
        i = j + 1
    source = "\n".join(inserting_lines) + ("\n" if source.endswith("\n") else "")
    normalized_inserting_field += inserting_count

    # GapComposer exposes its insertion state as a public field in this APK.
    lines = source.splitlines()
    inserting_count = 0
    i = 0
    while i < len(lines):
        if "Landroidx/compose/runtime/GapComposer;->getInserting()Z" not in lines[i]:
            i += 1
            continue
        invoke_regs = re.search(r"\{([^}]+)\}", lines[i])
        if not invoke_regs:
            raise SystemExit("FAIL: cannot parse GapComposer getInserting receiver")
        receiver_match = re.match(r"(v\d+|p\d+)", invoke_regs.group(1).strip())
        if not receiver_match:
            raise SystemExit("FAIL: cannot parse GapComposer getInserting receiver register")
        receiver = receiver_match.group(1)
        j = i + 1
        while j < len(lines) and (not lines[j].strip() or lines[j].strip().startswith(".")):
            j += 1
        if j >= len(lines):
            raise SystemExit("FAIL: getInserting call has no result instruction")
        result = re.match(r"\s*move-result\s+(v\d+|p\d+)\s*$", lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected getInserting result: " + lines[j])
        indent = re.match(r"^\s*", lines[i]).group(0)
        lines[i] = indent + "iget-boolean " + result.group(1) + ", " + receiver + ", Landroidx/compose/runtime/GapComposer;->inserting:Z"
        lines[j] = ""
        inserting_count += 1
        i = j + 1
    source = "\n".join(lines) + ("\n" if source.endswith("\n") else "")
    normalized_inserting_field += inserting_count

    # Updater is an inline wrapper around Composer; constructor-impl is identity.
    updater_pattern = re.compile(
        r"(?m)^\s*invoke-static(?:/range)? \{([^}]+)\}, "
        r"Landroidx/compose/runtime/Updater;->constructor-impl"
        r"\(Landroidx/compose/runtime/GapComposer;\)Landroidx/compose/runtime/GapComposer;\s*\n"
        r"\s*move-result-object (v\d+|p\d+)\s*$"
    )
    def inline_updater_constructor(match):
        regs = [x.strip() for x in match.group(1).split(",")]
        if len(regs) == 1:
            receiver = regs[0]
        elif len(regs) == 2 and regs[0].startswith("{"):
            receiver = regs[0]
        else:
            receiver = regs[0]
        receiver = receiver.strip("{} ").split(" .. ")[0].strip()
        return "    move-object/from16 " + match.group(2) + ", " + receiver
    source, updater_count = updater_pattern.subn(inline_updater_constructor, source)
    normalized_updater_constructor += updater_count

    # Updater is a Kotlin inline value wrapper around Composer. Its
    # constructor-impl is an identity conversion and is stripped by R8.
    updater_pattern = re.compile(
        r"(?m)^(\\s*)invoke-static \\{(v\\d+|p\\d+)\\}, "
        r"Landroidx/compose/runtime/Updater;->constructor-impl"
        r"\\(Landroidx/compose/runtime/GapComposer;\\)Landroidx/compose/runtime/GapComposer;\\s*\\n"
        r"\\s*move-result-object (v\\d+|p\\d+)\\s*$"
    )
    source, updater_count = updater_pattern.subn(
        lambda m: m.group(1) + "move-object " + m.group(3) + ", " + m.group(2),
        source
    )
    normalized_updater_constructor += updater_count

    # Updater is a Compose inline value class. Its constructor-impl is an
    # identity conversion and is stripped by R8 in the target APK.
    updater_lines = source.splitlines()
    updater_constructor_count = 0
    i = 0
    while i < len(updater_lines):
        if "Landroidx/compose/runtime/Updater;->constructor-impl(Landroidx/compose/runtime/GapComposer;)Landroidx/compose/runtime/GapComposer;" not in updater_lines[i]:
            i += 1
            continue
        registers = re.search(r"\{([^}]+)\}", updater_lines[i])
        if not registers:
            raise SystemExit("FAIL: Updater constructor-impl has no register list")
        receiver = re.match(r"(v\d+|p\d+)", registers.group(1).strip())
        if not receiver:
            raise SystemExit("FAIL: unexpected Updater constructor-impl receiver")
        j = i + 1
        while j < len(updater_lines) and not updater_lines[j].strip():
            j += 1
        if j >= len(updater_lines):
            raise SystemExit("FAIL: Updater constructor-impl has no result")
        result = re.match(r"\s*move-result-object\s+(v\d+|p\d+)\s*$", updater_lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected Updater constructor-impl result: " + updater_lines[j])
        updater_lines[i] = "    move-object " + result.group(1) + ", " + receiver.group(1)
        for k in range(i + 1, j + 1):
            updater_lines[k] = ""
        updater_constructor_count += 1
        i = j + 1
    source = "\n".join(updater_lines) + ("\n" if source.endswith("\n") else "")
    normalized_updater_constructor += updater_constructor_count

    # ComposeUiNode.Companion getter methods are stripped, but their
    # singleton setter fields remain. Replace the accessor/result pairs with
    # direct field loads using the retained optimized ABI.
    setter_fields = {
        "getVirtualConstructor()Lkotlin/jvm/functions/Function0;": ("VirtualConstructor", "Landroidx/compose/ui/node/LayoutNode$Companion$Constructor$1;"),
        "getApplyOnDeactivatedNodeAssertion()Lkotlin/jvm/functions/Function1;": ("ApplyOnDeactivatedNodeAssertion", "Landroidx/compose/ui/node/OwnerSnapshotObserver$onCommitAffectingLayout$1;"),
        "getSetModifier()Lkotlin/jvm/functions/Function2;": ("SetModifier", "Landroidx/compose/ui/node/ComposeUiNode$Companion$SetModifier$1;"),
        "getSetMeasurePolicy()Lkotlin/jvm/functions/Function2;": ("SetMeasurePolicy", "Landroidx/compose/ui/node/ComposeUiNode$Companion$SetModifier$1;"),
        "getSetCompositeKeyHash()Lkotlin/jvm/functions/Function2;": ("SetCompositeKeyHash", "Landroidx/compose/ui/node/ComposeUiNode$Companion$SetModifier$1;"),
        "getSetResolvedCompositionLocals()Lkotlin/jvm/functions/Function2;": ("SetResolvedCompositionLocals", "Landroidx/compose/ui/node/ComposeUiNode$Companion$SetModifier$1;"),
        "getApplyOnDeactivatedNodeAssertion()Lkotlin/jvm/functions/Function1;": ("ApplyOnDeactivatedNodeAssertion", "Landroidx/compose/ui/node/OwnerSnapshotObserver$onCommitAffectingLayout$1;"),
    }
    setter_lines = source.splitlines()
    setter_count = 0
    i = 0
    while i < len(setter_lines):
        selected = next((value for key, value in setter_fields.items() if "ComposeUiNode$Companion;->" + key in setter_lines[i]), None)
        if selected is None:
            i += 1
            continue
        field_name, field_type = selected
        j = i + 1
        while j < len(setter_lines) and not setter_lines[j].strip():
            j += 1
        if j >= len(setter_lines):
            raise SystemExit("FAIL: ComposeUiNode setter getter has no result")
        result = re.match(r"\s*move-result-object\s+(v\d+|p\d+)\s*$", setter_lines[j])
        if not result:
            raise SystemExit("FAIL: unexpected ComposeUiNode setter getter result: " + setter_lines[j])
        setter_lines[i] = "    sget-object " + result.group(1) + ", Landroidx/compose/ui/node/ComposeUiNode$Companion;->" + field_name + ":" + field_type
        for k in range(i + 1, j + 1):
            setter_lines[k] = ""
        setter_count += 1
        i = j + 1
    source = "\n".join(setter_lines) + ("\n" if source.endswith("\n") else "")
    normalized_node_setters += setter_count

    # Source/trace instrumentation is compiler metadata only. The target APK
    # has these calls stripped, so remove them from the injected helper too.
    source = re.sub(
        r"(?m)^\s*invoke-static(?:/range)? \{[^}]*\}, "
        r"Landroidx/compose/runtime/ComposerKt;->"
        r"(?:sourceInformation|sourceInformationMarkerStart|sourceInformationMarkerEnd|"
        r"traceEventStart|traceEventEnd)\([^\n]*\)V\s*\n",
        "",
        source
    )

    # Tracing is optional. Replace its predicate with false and drop the
    # matching call so no stripped ComposerKt symbol remains.
    source = re.sub(
        r"(?m)^\s*invoke-static \{\}, "
        r"Landroidx/compose/runtime/ComposerKt;->isTraceInProgress\(\)Z\s*\n"
        r"\s*move-result(?:-object)? (v\d+|p\d+)\s*$",
        lambda m: "    const/4 " + m.group(1) + ", 0x0",
        source
    )

    # Dp is an inline value class; constructor-impl is an identity conversion.
    pattern = re.compile(
        r"(?m)^(\s*)invoke-static(?:/range)? \{([^}]+)\}, "
        r"Landroidx/compose/ui/unit/Dp;->constructor-impl\(F\)F\s*\n"
        r"\s*move-result(?:-object)? (v\d+|p\d+)\s*$"
    )
    def inline_dp(m):
        regs = [x.strip() for x in m.group(2).split(",")]
        if len(regs) != 1:
            raise SystemExit("FAIL: unexpected Dp constructor register layout")
        return f"{m.group(1)}move {m.group(3)}, {regs[0]}"
    source, _ = pattern.subn(inline_dp, source)

    # D8 may allocate temporaries above v15, but several Dalvik formats used
    # by Kotlin's generated cache lambdas only encode four-bit registers.
    # Widen const/4 destinations to const/16 and move/from16 destinations to
    # move/16 when their destination is above v15. These forms preserve values
    # and semantics while allowing the high register indices emitted by D8.
    def widen_narrow_destination(match):
        indent, opcode, register, tail = match.groups()
        number = int(register[1:])
        if number <= 15:
            return match.group(0)
        if opcode == "const/4":
            return f"{indent}const/16 {register},{tail}"
        return f"{indent}move/16 {register},{tail}"

    source, widened_const_count = re.subn(
        r"(?m)^(\s*)(const/4) (v\d+|p\d+),(.*)$",
        widen_narrow_destination,
        source
    )
    source, widened_move_count = re.subn(
        r"(?m)^(\s*)(move/from16) (v\d+|p\d+),(.*)$",
        widen_narrow_destination,
        source
    )

    if source != original:
        path.write_text(source, encoding="utf-8")
        changed += 1

# Keep the narrow iget instruction inside a tiny accessor method whose
# receiver/destination live in v0/v1. The generated Compose function itself
# uses high registers, and iget-boolean only encodes 4-bit register operands.
abi_dir = root / "com/vlessforu/vpn/ui/components"
abi_dir.mkdir(parents=True, exist_ok=True)
abi_accessor = abi_dir / "ModeSwitchHelperAbi.smali"
abi_accessor.write_text(
    ".class public final Lcom/vlessforu/vpn/ui/components/ModeSwitchHelperAbi;\n"
    ".super Ljava/lang/Object;\n"
    ".source \"ModeSwitchHelper.kt\"\n"
    ".method public static getInserting(Landroidx/compose/runtime/GapComposer;)Z\n"
    "    .registers 2\n"
    "    iget-boolean v0, p0, Landroidx/compose/runtime/GapComposer;->inserting:Z\n"
    "    return v0\n"
    ".end method\n",
    encoding="utf-8"
)

helper_text = "\n".join(
    p.read_text(encoding="utf-8", errors="replace")
    for p in files if p.name == "ModeSwitchHelperKt.smali"
)
if "Landroidx/compose/foundation/BackgroundKt;" in helper_text:
    raise SystemExit("FAIL: injected selector depends on stripped Compose BackgroundKt")

# R8 stripped ComposablesKt from the target app. Scan every injected helper
# class, not just the main file, and report every remaining executable call.
composables_leftovers = []
for smali_path in files:
    for line_number, line in enumerate(smali_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if "Landroidx/compose/runtime/ComposablesKt;->" in line and line.lstrip().startswith("invoke-"):
            entry = f"{smali_path}:{line_number}: {line.strip()}"
            composables_leftovers.append(entry)
            print("COMPOSABLES_REMAINDER " + entry)
if composables_leftovers:
    raise SystemExit("FAIL: executable stripped ComposablesKt call remains in injected helper")

# Also expose non-invocation references (method descriptors, annotations,
# class literals). ART can fail to resolve a missing class before reaching
# an explicit invoke instruction.
for smali_path in files:
    smali_lines = smali_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line_number, line in enumerate(smali_lines, 1):
        if "ComposablesKt" in line:
            print(f"COMPOSABLES_CLASS_REFERENCE {smali_path}:{line_number}: {line.strip()}")

all_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in files)
for forbidden in (
    "Landroidx/compose/runtime/Composer;",
    "Modifier$Companion;->INSTANCE:",
    "Dp;->constructor-impl(F)F",
):
    if forbidden in all_text:
        raise SystemExit("FAIL: unnormalized helper ABI reference remains: " + forbidden)

if re.search(r"Modifier\$Companion;->(?<!\$)\$INSTANCE:", all_text):
    raise SystemExit("FAIL: invalid single-dollar Modifier companion singleton reference remains")

if normalized_node_setters < 1:
    raise SystemExit("FAIL: expected stripped ComposeUiNode setter getters were not mapped to retained fields")

if normalized_updater_constructor < 1:
    raise SystemExit("FAIL: expected Updater constructor-impl identity conversion was not normalized")

if normalized_updater_constructor < 1:
    raise SystemExit("FAIL: expected stripped Updater constructor-impl calls were not inlined")

if normalized_inserting_field < 1:
    raise SystemExit("FAIL: expected stripped GapComposer getInserting accessor was not mapped to its retained field")

if normalized_inserting_field < 1:
    raise SystemExit("FAIL: expected stripped GapComposer getInserting accessor was not mapped to field")

if normalized_node_constructor < 1:
    raise SystemExit("FAIL: expected stripped ComposeUiNode getConstructor calls were not mapped to Constructor singleton")

if normalized_applier_guard < 1:
    raise SystemExit("FAIL: expected stripped GapComposer getApplier guard was not folded")

if normalized_updater_constructor < 1:
    raise SystemExit("FAIL: expected stripped Updater constructor identity calls were not normalized")

if normalized_modifier_materialize < 1:
    raise SystemExit("FAIL: expected stripped ComposedModifierKt materialization calls were not inlined")

if normalized_local_map < 1:
    raise SystemExit("FAIL: expected GapComposer local-map accessor was not mapped to target ABI")

if normalized_should_execute < 1 and "Landroidx/compose/runtime/GapComposer;->shouldExecute(IZ)Z" not in all_text:
    raise SystemExit("FAIL: no target-compatible GapComposer shouldExecute(IZ)Z call was found")

# Some Compose compiler versions no longer emit the optional composite-key helper.
# The executable-call scan above is authoritative: fail only if a stripped call remains.

if normalized_empty_sentinel < 1:
    raise SystemExit("FAIL: expected stripped GapComposer companion access was not normalized")

if "Landroidx/compose/runtime/GapComposer;->Companion:" in all_text:
    for smali_path in files:
        smali_lines = smali_path.read_text(encoding="utf-8", errors="replace").splitlines()
        for line_index, line in enumerate(smali_lines):
            if "Landroidx/compose/runtime/GapComposer;->Companion:" in line:
                print(f"UNNORMALIZED GapComposer companion at {smali_path}:{line_index + 1}")
                for context_line in smali_lines[max(0, line_index - 8):line_index + 28]:
                    print(context_line)
    raise SystemExit("FAIL: stripped GapComposer Companion field reference remains")

if "Landroidx/compose/runtime/GapComposer$Companion;->getEmpty()Ljava/lang/Object;" in all_text:
    raise SystemExit("FAIL: stripped GapComposer getEmpty companion method remains")

if "Landroidx/compose/runtime/GapComposer;->shouldExecute(ZI)Z" in all_text:
    raise SystemExit("FAIL: shouldExecute argument order does not match target GapComposer ABI")

if re.search(r"(?m)^\s*invoke-interface(?:/range)? \{[^}]+\}, Landroidx/compose/runtime/GapComposer;->", all_text):
    raise SystemExit("FAIL: GapComposer is a class in the target APK; interface dispatch remains")

if re.search(r"(?m)^\s*invoke-static(?:/range)? \{[^}]*\}, Landroidx/compose/runtime/ComposerKt;->(?:sourceInformation|sourceInformationMarkerStart|sourceInformationMarkerEnd|traceEventStart|traceEventEnd)\(", all_text):
    raise SystemExit("FAIL: stripped Compose source/trace invocation remains")

print(f"PASS: normalized Compose helper ABI in {changed} smali files; Empty sentinel rewrites={normalized_empty_sentinel}.")
