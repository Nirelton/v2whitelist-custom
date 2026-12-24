#!/usr/bin/env python3
"""Restore a safe URL for the built-in VlessForU feed before OkHttp sees it."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
matches = [p for d in root.iterdir() if d.is_dir() and d.name.startswith("smali")
           for p in d.rglob("ServerRepository.smali")
           if p.as_posix().endswith("/com/vlessforu/vpn/data/ServerRepository.smali")]
if len(matches) != 1:
    raise SystemExit("Expected one ServerRepository.smali, found: " + repr([str(p) for p in matches]))
path = matches[0]
source = path.read_text(encoding="utf-8")

signature = ".method public static fetchAndStore(Lokhttp3/OkHttpClient;Lcom/vlessforu/vpn/data/Subscription;Z)Ljava/util/List;"
start = source.find(signature)
end = source.find(".end method", start)
if start < 0 or end < 0:
    raise SystemExit("ServerRepository.fetchAndStore() not found")
body = source[start:end]

anchor = """    invoke-virtual/range {p1 .. p1}, Lcom/vlessforu/vpn/data/Subscription;->getUrl()Ljava/lang/String;
    move-result-object v2

    invoke-virtual {v0, v2}, Lokhttp3/Dispatcher;->url(Ljava/lang/String;)V"""
replacement = """    invoke-virtual/range {p1 .. p1}, Lcom/vlessforu/vpn/data/Subscription;->getUrl()Ljava/lang/String;
    move-result-object v2
    # Some persisted builtin objects can carry a blank URL despite the canonical
    # built-in factory having a valid feed. Normalize and restore that known feed.
    invoke-virtual {v2}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v2
    invoke-static {v2}, Landroid/text/TextUtils;->isEmpty(Ljava/lang/CharSequence;)Z
    move-result v38
    if-eqz v38, :builtin_url_ready
    const-string v2, "https://sub.vlessfo.ru/vlessforu/working_configs.txt"
    :builtin_url_ready
    invoke-virtual {v0, v2}, Lokhttp3/Dispatcher;->url(Ljava/lang/String;)V"""

if "builtin_url_ready" not in body:
    if body.count(anchor) != 1:
        raise SystemExit("Built-in URL/OkHttp dispatcher anchor changed; refusing unsafe patch")
    body = body.replace(anchor, replacement, 1)
    source = source[:start] + body + source[end:]
    path.write_text(source, encoding="utf-8")

# Static postcondition: fallback must be inside the builtin branch and precede Request creation.
start = source.find(signature)
end = source.find(".end method", start)
body = source[start:end]
fallback = 'const-string v2, "https://sub.vlessfo.ru/vlessforu/working_configs.txt"'
if body.count(fallback) != 1 or body.find("builtin_url_ready") < 0:
    raise SystemExit("Built-in URL fallback was not installed exactly once")
if body.find(fallback) > body.find("Lokhttp3/Dispatcher;->url"):
    raise SystemExit("Built-in URL fallback is placed after the OkHttp URL call")
print("Built-in subscription URL guard installed: blank URL falls back to the canonical VlessForU feed.")
