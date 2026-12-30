#!/usr/bin/env python3
"""Stage 2D: safe high-register Yandex route insertion."""
from pathlib import Path
import re, subprocess, sys
root = Path(sys.argv[1]).resolve()
script = Path(__file__).resolve().parents[1] / "vlessforu-build" / "patch_yandex.py"
subprocess.run([sys.executable, str(script), str(root)], check=True)
path = root / "smali/com/vlessforu/vpn/data/ServerRepository.smali"
source = path.read_text(encoding="utf-8")
start = source.find(".method public final refreshFromNetwork-yxL6bBk(")
end = source.find(".end method", start)
if start < 0 or end < 0: raise SystemExit("ERROR: refreshFromNetwork method missing")
method = source[start:end]
m = re.search(r"(?m)^(\s*)\.locals\s+(\d+)\s*$", method)
if not m: raise SystemExit("ERROR: .locals declaration missing")
base = int(m.group(2))
marker = "    # Append only after the normal tunnel/direct ordering is finalized.\n"
bs = method.find(marker)
be = method.find("    move-object v4, v14\n", bs)
if bs < 0 or be < 0: raise SystemExit("ERROR: Stage 2C route block missing")
be += len("    move-object v4, v14\n")
# Reserve v(base)..v(base+4). All invokes use /range, which supports
# register indices above v15. The argument windows are deliberately contiguous.
block = f"""    # Append only after the normal tunnel/direct ordering is finalized.
    const-wide/16 v{base}, 0x3a98
    invoke-static/range {{v{base} .. v{base+1}}}, Lcom/vlessforu/vpn/net/YandexTranslate;->createClient(J)Lokhttp3/OkHttpClient;
    move-result-object v{base+1}
    new-instance v{base+2}, Lkotlin/Pair;
    const-string v{base+3}, "yandex-fallback"
    move-object/from16 v{base+4}, v{base+1}
    invoke-direct/range {{v{base+2} .. v{base+4}}}, Lkotlin/Pair;-><init>(Ljava/lang/Object;Ljava/lang/Object;)V
    new-instance v{base}, Ljava/util/ArrayList;
    invoke-direct/range {{v{base} .. v{base}}}, Ljava/util/ArrayList;-><init>()V
    move-object/from16 v{base+1}, v4
    invoke-virtual/range {{v{base} .. v{base+1}}}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    move-object/from16 v{base+1}, v{base+2}
    invoke-virtual/range {{v{base} .. v{base+1}}}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    move-object/from16 v4, v{base}
"""
method = method[:bs] + block + method[be:]
method = re.sub(r"(?m)^(\s*)\.locals\s+\d+\s*$", lambda x: f"{x.group(1)}.locals {base+5}", method, count=1)
source = source[:start] + method + source[end:]
path.write_text(source, encoding="utf-8")
# Structural guard: every invoke with the newly allocated high registers is /range.
injected = method[method.find(marker):]
if re.search(r"invoke-(?:static|direct|virtual)\s+\{v(?:1[6-9]|[2-9]\d)", injected):
    raise SystemExit("ERROR: high register used in a non-range invoke")
if method.count("YandexTranslate;->createClient(J)") != 1:
    raise SystemExit("ERROR: Yandex client call is not unique")
print(f"STAGE2D_DALVIK_RANGE_ENCODING_OK locals={base+5}")
