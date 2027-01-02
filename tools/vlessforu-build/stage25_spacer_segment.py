#!/usr/bin/env python3
"""Stage 25: extend the original BLACK/WHITE switch with an inert weighted spacer."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith('smali')]
if not smali_dirs:
    raise SystemExit('No smali directories')

def find(rel):
    hits = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f'Expected one {rel}, found {hits}')
    return hits[0]

mode_path = find('com/vlessforu/vpn/ui/components/ModeBarKt.smali')
mode = mode_path.read_text(encoding='utf-8')
sig = '.method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V'
a = mode.find(sig)
b = mode.find('.end method', a)
if a < 0 or b < 0:
    raise SystemExit('ModeToggleSwitch method not found')
body = mode[a:b]
old = 'const/high16 v4, 0x43780000    # 248.0f'
if body.count(old) != 1:
    raise SystemExit('Expected exactly one original 248dp width constant')
body = body.replace(old, 'const/high16 v4, 0x43b40000    # 360.0f', 1)
mode = mode[:a] + body + mode[b:]
mode_path.write_text(mode, encoding='utf-8')

text_path = find('androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali')
t = text_path.read_text(encoding='utf-8')
old_const = '    const/high16 v6, 0x40000000    # 2.0f'
if t.count(old_const) != 1 or t.count('    div-float/2addr v0, v6') != 1:
    raise SystemExit('Expected exactly one original thumb-width division by two')
t = t.replace(old_const, '    const/high16 v6, 0x40400000    # 3.0f', 1)

join = '    goto :goto_19\n'
if t.count(join) != 1:
    raise SystemExit('Expected exactly one executed-path Row join')
spacer = '''    # Stage25: third inert segment slot, equal weight to BLACK and WHITE.
    new-instance v2, Landroidx/compose/foundation/layout/LayoutWeightElement;
    const/high16 v3, 0x3f800000    # 1.0f
    const/4 v4, 0x1
    invoke-direct {v2, v3, v4}, Landroidx/compose/foundation/layout/LayoutWeightElement;-><init>(FZ)V
    invoke-static {v5, v2}, Landroidx/compose/foundation/layout/OffsetKt;->Spacer(Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V

'''
t = t.replace(join, spacer + join, 1)
text_path.write_text(t, encoding='utf-8')

mode_check = mode_path.read_text(encoding='utf-8')
ma = mode_check.find(sig)
mb = mode_check.find('.end method', ma)
assert '0x43b40000' in mode_check[ma:mb]
assert '0x43780000' not in mode_check[ma:mb]
check = text_path.read_text(encoding='utf-8')
assert check.count('const/high16 v6, 0x40400000    # 3.0f') == 1
assert check.count('LayoutWeightElement;-><init>(FZ)V') >= 1
assert check.count('OffsetKt;->Spacer(Landroidx/compose/runtime/GapComposer;Landroidx/compose/ui/Modifier;)V') >= 1
assert 'const-string v42, "TEST"' not in check
assert 'vfu_test_' not in check
print('STAGE25_SPACER_OK: original BLACK/WHITE composables unchanged; track 360dp; thumb width /3; third inert weighted Spacer')
