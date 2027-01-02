#!/usr/bin/env python3
"""Stage 24: add a visual-only TEST segment to the existing BLACK/WHITE switch."""
from pathlib import Path
import re, sys
root = Path(sys.argv[1]).resolve()
smali_dirs = [p for p in root.iterdir() if p.is_dir() and p.name.startswith('smali')]
if not smali_dirs:
    raise SystemExit('No smali directories')

def find(rel):
    hits = [d / rel for d in smali_dirs if (d / rel).is_file()]
    if len(hits) != 1:
        raise SystemExit(f'Expected one {rel}, found {hits}')
    return hits[0]

def get_method(src, signature):
    a = src.find(signature)
    b = src.find('.end method', a)
    if a < 0 or b < 0:
        raise SystemExit('Missing method: ' + signature)
    return a, b, src[a:b]

# Widen the existing switch without changing its original BLACK/WHITE callback.
mode_path = find('com/vlessforu/vpn/ui/components/ModeBarKt.smali')
mode = mode_path.read_text(encoding='utf-8')
sig = '.method public static final ModeToggleSwitch(ZLkotlin/jvm/functions/Function1;Landroidx/compose/ui/Modifier;Landroidx/compose/runtime/GapComposer;I)V'
a, b, body = get_method(mode, sig)
old_width = 'const/high16 v4, 0x43780000    # 248.0f'
if body.count(old_width) != 1:
    raise SystemExit('Original switch width anchor changed')
body = body.replace(old_width, 'const/high16 v4, 0x43b40000    # 360.0f', 1)
mode = mode[:a] + body + mode[b:]
mode_path.write_text(mode, encoding='utf-8')

# The moving thumb and each of the three segments use one third of the track.
text_path = find('androidx/compose/foundation/text/TextFieldScrollKt$$ExternalSyntheticLambda0.smali')
t = text_path.read_text(encoding='utf-8')
div = '    div-float/2addr v0, v6'
div_at = t.find(div)
width_at = t.rfind('    const/high16 v6, 0x40000000', 0, div_at)
if div_at < 0 or width_at < 0 or t.find(div, div_at + 1) >= 0:
    raise SystemExit('Expected one original two-segment width division')
t = t[:width_at] + t[width_at:].replace(
    '    const/high16 v6, 0x40000000',
    '    const/high16 v6, 0x40400000    # 3.0f', 1
)

# Clone the existing WHITE segment's exact Compose styling as a third, inert
# segment. No state store, helper class, callback or VPN business logic added.
white_start_marker = '    if-eqz v27, :cond_1f'
join_marker = '    :goto_19'
if t.count(white_start_marker) != 1 or t.count(join_marker) != 1:
    raise SystemExit('WHITE segment or Row join anchor changed')
start = t.index(white_start_marker)
end = t.index(join_marker, start)
white_block = t[start:end]
if white_block.count('    goto :goto_19') != 1:
    raise SystemExit('WHITE segment exit anchor changed')

original_white = white_block.replace('    goto :goto_19', '    goto :vfu_test_segment_start', 1)
labels = re.findall(r'^\s*(:[A-Za-z0-9_]+)\s*$', white_block, re.M)
clone = white_block
for label in sorted(set(labels), key=len, reverse=True):
    clone = clone.replace(label, ':vfu_test_' + label[1:])
clone = clone.replace('"whitelist_text_color"', '"test_segment_text_color"')
text_call = '    invoke-static/range {v42 .. v64}, Landroidx/compose/material3/TextKt;->Text-Nvy7gAk'
if clone.count(text_call) != 1:
    raise SystemExit('WHITE Text call anchor changed')
clone = clone.replace(text_call, '    const-string v42, "TEST"\n' + text_call, 1)

# Remove the clickable modifier setup entirely. TEST is visual-only and inert.
click_start = clone.find('    invoke-virtual {v5}, Landroidx/compose/runtime/GapComposer;->rememberedValue()Ljava/lang/Object;')
click_call = '    invoke-static/range {v16 .. v22}, Landroidx/compose/foundation/ImageKt;->clickable-O2vRcR0$default'
click_end = clone.find(click_call, click_start)
if click_start < 0 or click_end < 0:
    raise SystemExit('Cloned segment clickable setup not found')
click_end = clone.find('    move-result-object v4', click_end)
if click_end < 0:
    raise SystemExit('Cloned segment clickable result not found')
click_end += len('    move-result-object v4')
clone = clone[:click_start] + '    move-object/from16 v4, v16' + clone[click_end:]
clone = '    const/16 v27, 0x0\n' + clone

insert = '    :vfu_test_segment_start\n' + clone
t = t[:start] + original_white + insert + t[end:]
text_path.write_text(t, encoding='utf-8')

# Static postflight checks.
mode = mode_path.read_text(encoding='utf-8')
_, _, body = get_method(mode, sig)
assert '0x43b40000' in body
text = text_path.read_text(encoding='utf-8')
assert text.count('const-string v42, "TEST"') == 1
assert 'test_segment_text_color' in text
assert text.count('LayoutWeightElement;-><init>(FZ)V') >= 3
assert 'AutoModeStore' not in text and 'AutoModeClick' not in text and 'ModeFilterCallback' not in mode
assert 'goto :vfu_test_segment_start' in text
test_block = text[text.index(':vfu_test_segment_start'):text.index('    :goto_19', text.index(':vfu_test_segment_start'))]
assert '    goto :goto_19' in test_block
assert 'clickable-O2vRcR0$default' not in test_block
print('STAGE24_TEST_SEGMENT_OK: original switch widened to 360dp; three equal visual segments BLACK/WHITE/TEST; TEST has no click callback or mode logic')
