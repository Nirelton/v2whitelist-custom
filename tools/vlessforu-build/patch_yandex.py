#!/usr/bin/env python3
"""Add a last-resort Yandex Translate route after normal tunnel/direct routes."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
smali = root / "smali"

def put(rel, data):
    p = smali / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data, encoding="utf-8")

def get(rel):
    p = smali / rel
    if not p.exists():
        raise SystemExit("Missing expected smali file: " + str(p))
    return p, p.read_text(encoding="utf-8")

put("com/vlessforu/vpn/net/YandexTranslate.smali", r""".class public final Lcom/vlessforu/vpn/net/YandexTranslate;
.super Ljava/lang/Object;
.method public static createClient(J)Lokhttp3/OkHttpClient;
 .locals 4
 invoke-static/range {p0 .. p1}, Lcom/vlessforu/vpn/net/Http;->direct(J)Lokhttp3/OkHttpClient;
 move-result-object v0
 invoke-virtual {v0}, Lokhttp3/OkHttpClient;->newBuilder()Lokhttp3/OkHttpClient$Builder;
 move-result-object v1
 iget-object v2, v1, Lokhttp3/OkHttpClient$Builder;->interceptors:Ljava/util/ArrayList;
 new-instance v3, Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;
 invoke-direct {v3}, Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;-><init>()V
 invoke-virtual {v2, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
 new-instance v0, Lokhttp3/OkHttpClient;
 invoke-direct {v0, v1}, Lokhttp3/OkHttpClient;-><init>(Lokhttp3/OkHttpClient$Builder;)V
 return-object v0
.end method
""")

put("com/vlessforu/vpn/net/YandexTranslateInterceptor.smali", r""".class public final Lcom/vlessforu/vpn/net/YandexTranslateInterceptor;
.super Ljava/lang/Object;
.implements Lokhttp3/Interceptor;
.method public constructor <init>()V
 .locals 0
 invoke-direct {p0}, Ljava/lang/Object;-><init>()V
 return-void
.end method
.method public intercept(Lokhttp3/internal/http/RealInterceptorChain;)Lokhttp3/Response;
 .locals 20
 move-object/from16 v6, p1
 iget-object v0, v6, Lokhttp3/internal/http/RealInterceptorChain;->request:Lokhttp3/Request;
 iget-object v1, v0, Lokhttp3/Request;->url:Ljava/lang/Object;
 invoke-virtual {v1}, Ljava/lang/Object;->toString()Ljava/lang/String;
 move-result-object v1
 const-string v2, "https://translate.yandex.ru/translate?lang=en-ru&view=compact&url="
 const-string v3, "UTF-8"
 invoke-static {v1, v3}, Ljava/net/URLEncoder;->encode(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v2, v1}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v1
 new-instance v2, Lokhttp3/Dispatcher;
 const/16 v3, 0xb
 invoke-direct {v2, v3}, Lokhttp3/Dispatcher;-><init>(I)V
 invoke-virtual {v2, v1}, Lokhttp3/Dispatcher;->url(Ljava/lang/String;)V
 const-string v3, "User-Agent"
 const-string v4, "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Dispatcher;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v3, "Accept"
 const-string v4, "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Dispatcher;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v3, "Accept-Language"
 const-string v4, "en-US,en;q=0.9,ru;q=0.8"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Dispatcher;->header(Ljava/lang/String;Ljava/lang/String;)V
 new-instance v1, Lokhttp3/Request;
 invoke-direct {v1, v2}, Lokhttp3/Request;-><init>(Lokhttp3/Dispatcher;)V
 invoke-virtual {v6, v1}, Lokhttp3/internal/http/RealInterceptorChain;->proceed(Lokhttp3/Request;)Lokhttp3/Response;
 move-result-object v1
 iget-boolean v2, v1, Lokhttp3/Response;->isSuccessful:Z
 if-eqz v2, :http_error
 iget-object v2, v1, Lokhttp3/Response;->body:Lokhttp3/ResponseBody;
 invoke-virtual {v2}, Lokhttp3/ResponseBody;->string()Ljava/lang/String;
 move-result-object v2
 sget-object v3, Ljava/util/Locale;->US:Ljava/util/Locale;
 invoke-virtual {v2, v3}, Ljava/lang/String;->toLowerCase(Ljava/util/Locale;)Ljava/lang/String;
 move-result-object v3
 const-string v4, "captcha"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_error
 const-string v4, "smartcaptcha"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_error
 const-string v4, "too many requests"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_error
 const-string v4, "(?is)<pre[^>]*>(.*?)</pre>"
 invoke-static {v4}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;
 move-result-object v4
 invoke-virtual {v4, v2}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;
 move-result-object v4
 invoke-virtual {v4}, Ljava/util/regex/Matcher;->find()Z
 move-result v5
 if-eqz v5, :use_full_html
 const/4 v5, 0x1
 invoke-virtual {v4, v5}, Ljava/util/regex/Matcher;->group(I)Ljava/lang/String;
 move-result-object v2
 :use_full_html
 const/4 v4, 0x0
 invoke-static {v2, v4}, Landroid/text/Html;->fromHtml(Ljava/lang/String;I)Landroid/text/Spanned;
 move-result-object v2
 invoke-interface {v2}, Ljava/lang/CharSequence;->toString()Ljava/lang/String;
 move-result-object v2
 invoke-virtual {v2}, Ljava/lang/String;->trim()Ljava/lang/String;
 move-result-object v2
 invoke-virtual {v2}, Ljava/lang/String;->length()I
 move-result v3
 const/16 v4, 0x14
 if-lt v3, v4, :invalid_content
 const-string v4, "<html"
 invoke-virtual {v2, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :invalid_content
 const-string v4, "(?is).*(vless|vmess|trojan|ssr?|hysteria2?|hy2|tuic|wireguard|awg)://.*"
 invoke-virtual {v2, v4}, Ljava/lang/String;->matches(Ljava/lang/String;)Z
 move-result v4
 if-eqz v4, :try_base64
 goto :valid_content
 :try_base64
 # Some providers publish a base64-encoded subscription body. Decode it
 # only when the response is not already a URI list, then verify its payload.
 const-string v5, "\s+"
 const-string v7, ""
 invoke-virtual {v2, v5, v7}, Ljava/lang/String;->replaceAll(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
 move-result-object v4
 const/4 v5, 0x2
 invoke-static {v4, v5}, Landroid/util/Base64;->decode(Ljava/lang/String;I)[B
 move-result-object v4
 new-instance v5, Ljava/lang/String;
 const-string v7, "UTF-8"
 invoke-direct {v5, v4, v7}, Ljava/lang/String;-><init>([BLjava/lang/String;)V
 const-string v4, "(?is).*(vless|vmess|trojan|ssr?|hysteria2?|hy2|tuic|wireguard|awg)://.*"
 invoke-virtual {v5, v4}, Ljava/lang/String;->matches(Ljava/lang/String;)Z
 move-result v4
 if-eqz v4, :invalid_content
 move-object v2, v5
 :valid_content
 new-instance v3, Lokio/Buffer;
 invoke-direct {v3}, Lokio/Buffer;-><init>()V
 invoke-virtual {v3, v2}, Lokio/Buffer;->writeUtf8(Ljava/lang/String;)V
 iget-wide v4, v3, Lokio/Buffer;->size:J
 new-instance v7, Lokhttp3/ResponseBody$Companion$asResponseBody$1;
 invoke-direct {v7, v4, v5, v3}, Lokhttp3/ResponseBody$Companion$asResponseBody$1;-><init>(JLokio/Buffer;)V
 invoke-virtual {v1}, Lokhttp3/Response;->newBuilder()Lokhttp3/Response$Builder;
 move-result-object v8
 iput-object v0, v8, Lokhttp3/Response$Builder;->request:Lokhttp3/Request;
 iput-object v7, v8, Lokhttp3/Response$Builder;->body:Lokhttp3/ResponseBody;
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 invoke-virtual {v8}, Lokhttp3/Response$Builder;->build()Lokhttp3/Response;
 move-result-object v0
 return-object v0
 :http_error
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 new-instance v0, Ljava/io/IOException;
 const-string v1, "Yandex Translate HTTP failure"
 invoke-direct {v0, v1}, Ljava/io/IOException;-><init>(Ljava/lang/String;)V
 throw v0
 :captcha_error
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 new-instance v0, Ljava/io/IOException;
 const-string v1, "Yandex Translate CAPTCHA or rate limit"
 invoke-direct {v0, v1}, Ljava/io/IOException;-><init>(Ljava/lang/String;)V
 throw v0
 :invalid_content
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 new-instance v0, Ljava/io/IOException;
 const-string v1, "Yandex Translate returned invalid subscription content"
 invoke-direct {v0, v1}, Ljava/io/IOException;-><init>(Ljava/lang/String;)V
 throw v0
.end method
""")

p, s = get("com/vlessforu/vpn/data/ServerRepository.smali")
if "YandexTranslate;->createClient(J)" not in s:
    a = s.find(".method public final refreshFromNetwork-yxL6bBk(")
    b = s.find(".end method", a)
    if a < 0 or b < 0:
        raise SystemExit("refreshFromNetwork method not found")
    body = s[a:b]
    anchor = "    :goto_1\n"
    code = """    :goto_1
    # Append only after the normal tunnel/direct ordering is finalized.
    # The standard clients remain first; Yandex is the last ordinary transport.
    const-wide/16 v16, 0x3a98
    invoke-static/range {v16 .. v17}, Lcom/vlessforu/vpn/net/YandexTranslate;->createClient(J)Lokhttp3/OkHttpClient;
    move-result-object v17
    new-instance v15, Lkotlin/Pair;
    const-string v16, "yandex-fallback"
    invoke-direct/range {v15 .. v17}, Lkotlin/Pair;-><init>(Ljava/lang/Object;Ljava/lang/Object;)V
    new-instance v14, Ljava/util/ArrayList;
    invoke-direct {v14}, Ljava/util/ArrayList;-><init>()V
    invoke-virtual {v14, v4}, Ljava/util/ArrayList;->addAll(Ljava/util/Collection;)Z
    invoke-virtual {v14, v15}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z
    move-object v4, v14
"""
    if anchor not in body:
        raise SystemExit("post-reversal refresh route anchor changed")
    body = body.replace(anchor, code, 1)
    s = s[:a] + body + s[b:]
    put("com/vlessforu/vpn/data/ServerRepository.smali", s)

# Structural checks: the Yandex route must be appended after normal route reversal.
repo_text = (smali / "com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
a = repo_text.find(".method public final refreshFromNetwork-yxL6bBk(")
b = repo_text.find(".end method", a)
body = repo_text[a:b]
if body.find(":goto_1") > body.find("YandexTranslate;->createClient(J)"):
    raise SystemExit("Yandex route is not after normal route ordering")
if body.count("YandexTranslate;->createClient(J)") != 1:
    raise SystemExit("Yandex route insertion is not unique")
if "get_whitelistMode" in body[body.find("YandexTranslate;->createClient(J)")-600:body.find("YandexTranslate;->createClient(J)")]:
    raise SystemExit("Yandex fallback must not be restricted to whitelist mode")
if "yandex-fallback" not in body:
    raise SystemExit("Yandex fallback route label missing")
print("Yandex fallback patched: appended after normal tunnel/direct routes; only used after preceding routes fail.")
