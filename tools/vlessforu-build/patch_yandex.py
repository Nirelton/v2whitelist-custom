#!/usr/bin/env python3
"""Add a last-resort Yandex Translate route with strict HTML/URI extraction."""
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

put("com/vlessforu/vpn/net/YandexTranslateParser.smali", r""".class public final Lcom/vlessforu/vpn/net/YandexTranslateParser;
.super Ljava/lang/Object;
.method public static extract(Ljava/lang/String;)Ljava/lang/String;
 .locals 7
 const-string v0, "(?i)(?:vless|vmess|trojan|ssr?|hysteria2?|hy2|tuic|wireguard|awg)://[^\\s\"'<>]+"
 invoke-static {v0}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;
 move-result-object v0
 invoke-virtual {v0, p0}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;
 move-result-object v1
 new-instance v2, Ljava/lang/StringBuilder;
 invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V
 :extract_loop
 invoke-virtual {v1}, Ljava/util/regex/Matcher;->find()Z
 move-result v3
 if-eqz v3, :extract_done
 invoke-virtual {v1}, Ljava/util/regex/Matcher;->group()Ljava/lang/String;
 move-result-object v4
 const-string v5, "[),.;]+$"
 const-string v6, ""
 invoke-virtual {v4, v5, v6}, Ljava/lang/String;->replaceAll(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
 move-result-object v4
 invoke-virtual {v2}, Ljava/lang/StringBuilder;->length()I
 move-result v5
 if-lez v5, :extract_append
 const/16 v5, 0xa
 invoke-virtual {v2, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;
 :extract_append
 invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
 goto :extract_loop
 :extract_done
 invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
 move-result-object v0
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
 const-string v2, "https://translate.yandex.com/translate?view=compact&url="
 const-string v3, "UTF-8"
 invoke-static {v1, v3}, Ljava/net/URLEncoder;->encode(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
 move-result-object v1
 invoke-virtual {v2, v1}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v1
 const-string v2, "&lang=en-ru"
 invoke-virtual {v1, v2}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v1
 move-object v9, v1

 # Use the public OkHttp Request.Builder API; Dispatcher is a different class.
 new-instance v2, Lokhttp3/Request$Builder;
 const/4 v3, 0x0
 invoke-direct {v2, v3}, Lokhttp3/Request$Builder;-><init>(I)V
 invoke-virtual {v2, v1}, Lokhttp3/Request$Builder;->url(Ljava/lang/String;)V
 const-string v3, "User-Agent"
 const-string v4, "Mozilla/5.0 (Linux; Android 16) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v3, "Accept"
 const-string v4, "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v3, "Accept-Language"
 const-string v4, "en-US,en;q=0.9,ru;q=0.8"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v3, "Referer"
 const-string v4, "https://translate.yandex.com/"
 invoke-virtual {v2, v3, v4}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 new-instance v1, Lokhttp3/Request;
 invoke-direct {v1, v2}, Lokhttp3/Request;-><init>(Lokhttp3/Request$Builder;)V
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

 # Detect both explicit CAPTCHA pages and the newer "Are you not a robot?" challenge.
 const-string v4, "captcha"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_retry
 const-string v4, "showcaptcha"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_retry
 const-string v4, "are you not a robot"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_retry
 const-string v4, "smartcaptcha"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_retry
 const-string v4, "too many requests"
 invoke-virtual {v3, v4}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v4
 if-nez v4, :captcha_retry

 # Yandex's site proxy commonly places the translated source in PRE; otherwise parse the whole page.
 const-string v4, "(?is)<pre[^>]*>(.*?)</pre>"
 invoke-static {v4}, Ljava/util/regex/Pattern;->compile(Ljava/lang/String;)Ljava/util/regex/Pattern;
 move-result-object v4
 invoke-virtual {v4, v2}, Ljava/util/regex/Pattern;->matcher(Ljava/lang/CharSequence;)Ljava/util/regex/Matcher;
 move-result-object v4
 invoke-virtual {v4}, Ljava/util/regex/Matcher;->find()Z
 move-result v5
 if-eqz v5, :decode_html
 const/4 v5, 0x1
 invoke-virtual {v4, v5}, Ljava/util/regex/Matcher;->group(I)Ljava/lang/String;
 move-result-object v2
 :decode_html
 const/4 v4, 0x0
 invoke-static {v2, v4}, Landroid/text/Html;->fromHtml(Ljava/lang/String;I)Landroid/text/Spanned;
 move-result-object v2
 invoke-interface {v2}, Ljava/lang/CharSequence;->toString()Ljava/lang/String;
 move-result-object v2
 invoke-virtual {v2}, Ljava/lang/String;->trim()Ljava/lang/String;
 move-result-object v2

 # Extract only supported URI records. Never feed Yandex's HTML/UI boilerplate to the subscription parser.
 invoke-static {v2}, Lcom/vlessforu/vpn/net/YandexTranslateParser;->extract(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v4
 invoke-virtual {v4}, Ljava/lang/String;->isEmpty()Z
 move-result v5
 if-nez v5, :try_base64
 move-object v2, v4
 goto :valid_content

 :try_base64
 # Only attempt Base64 on a payload that actually consists of Base64 characters/whitespace.
 const-string v4, "(?s)[A-Za-z0-9+/=_\\-\\s]+"
 invoke-virtual {v2, v4}, Ljava/lang/String;->matches(Ljava/lang/String;)Z
 move-result v4
 if-eqz v4, :invalid_content
 const/4 v5, 0x0
 invoke-static {v2, v5}, Landroid/util/Base64;->decode(Ljava/lang/String;I)[B
 move-result-object v4
 new-instance v5, Ljava/lang/String;
 const-string v7, "UTF-8"
 invoke-direct {v5, v4, v7}, Ljava/lang/String;-><init>([BLjava/lang/String;)V
 invoke-static {v5}, Lcom/vlessforu/vpn/net/YandexTranslateParser;->extract(Ljava/lang/String;)Ljava/lang/String;
 move-result-object v4
 invoke-virtual {v4}, Ljava/lang/String;->isEmpty()Z
 move-result v7
 if-eqz v7, :base64_ok
 goto :invalid_content
 :base64_ok
 move-object v2, v4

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

 :captcha_retry
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 sget-object v10, Lcom/vlessforu/vpn/data/ServerRepository;->appContext:Landroid/content/Context;
 invoke-static {v10, v9}, Lcom/vlessforu/vpn/net/YandexCaptchaWebView;->solve(Landroid/content/Context;Ljava/lang/String;)Ljava/lang/String;
 move-result-object v10
 if-eqz v10, :captcha_error

 # Retry the same Yandex translation URL with the session cookies acquired by WebView.
 new-instance v11, Lokhttp3/Request$Builder;
 const/4 v12, 0x0
 invoke-direct {v11, v12}, Lokhttp3/Request$Builder;-><init>(I)V
 invoke-virtual {v11, v9}, Lokhttp3/Request$Builder;->url(Ljava/lang/String;)V
 const-string v12, "User-Agent"
 const-string v13, "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36"
 invoke-virtual {v11, v12, v13}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v12, "Accept"
 const-string v13, "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
 invoke-virtual {v11, v12, v13}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v12, "Accept-Language"
 const-string v13, "en-US,en;q=0.9,ru;q=0.8"
 invoke-virtual {v11, v12, v13}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v12, "Referer"
 const-string v13, "https://translate.yandex.com/"
 invoke-virtual {v11, v12, v13}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 const-string v12, "Cookie"
 invoke-virtual {v11, v12, v10}, Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V
 new-instance v14, Lokhttp3/Request;
 invoke-direct {v14, v11}, Lokhttp3/Request;-><init>(Lokhttp3/Request$Builder;)V
 invoke-virtual {v6, v14}, Lokhttp3/internal/http/RealInterceptorChain;->proceed(Lokhttp3/Request;)Lokhttp3/Response;
 move-result-object v1
 iget-boolean v11, v1, Lokhttp3/Response;->isSuccessful:Z
 if-eqz v11, :http_error
 iget-object v11, v1, Lokhttp3/Response;->body:Lokhttp3/ResponseBody;
 invoke-virtual {v11}, Lokhttp3/ResponseBody;->string()Ljava/lang/String;
 move-result-object v2
 sget-object v12, Ljava/util/Locale;->US:Ljava/util/Locale;
 invoke-virtual {v2, v12}, Ljava/lang/String;->toLowerCase(Ljava/util/Locale;)Ljava/lang/String;
 move-result-object v3
 const-string v12, "captcha"
 invoke-virtual {v3, v12}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v12
 if-nez v12, :captcha_error
 const-string v12, "showcaptcha"
 invoke-virtual {v3, v12}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v12
 if-nez v12, :captcha_error
 const-string v12, "smartcaptcha"
 invoke-virtual {v3, v12}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v12
 if-nez v12, :captcha_error
 const-string v12, "are you not a robot"
 invoke-virtual {v3, v12}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z
 move-result v12
 if-nez v12, :captcha_error
 # A successful cookie retry must rejoin the same HTML/URI parser as the
 # ordinary Yandex response. Without this jump it fell through into the
 # CAPTCHA error handler even when the retry returned valid subscription data.
 goto :decode_html
 :captcha_error
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 new-instance v0, Ljava/io/IOException;
 const-string v1, "Yandex Translate CAPTCHA or robot check; fallback unavailable"
 invoke-direct {v0, v1}, Ljava/io/IOException;-><init>(Ljava/lang/String;)V
 throw v0

 :invalid_content
 invoke-virtual {v1}, Lokhttp3/Response;->close()V
 new-instance v0, Ljava/io/IOException;
 const-string v1, "Yandex Translate returned no supported subscription URIs"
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

repo_text = (smali / "com/vlessforu/vpn/data/ServerRepository.smali").read_text(encoding="utf-8")
a = repo_text.find(".method public final refreshFromNetwork-yxL6bBk(")
b = repo_text.find(".end method", a)
body = repo_text[a:b]
call = body.find("YandexTranslate;->createClient(J)")
if call < 0 or body.count("YandexTranslate;->createClient(J)") != 1:
    raise SystemExit("Yandex fallback route insertion is not unique")
if body.find(":goto_1") > call:
    raise SystemExit("Yandex route is not after normal route ordering")
if "yandex-fallback" not in body:
    raise SystemExit("Yandex fallback route label missing")
p = smali / "com/vlessforu/vpn/net/YandexTranslateInterceptor.smali"
interceptor = p.read_text(encoding="utf-8")
retry_start = interceptor.rfind("\n :captcha_retry\n")
retry_end = interceptor.rfind("\n :captcha_error\n")
if retry_start < 0 or retry_end < 0:
    raise SystemExit("Yandex CAPTCHA retry block boundaries changed")
retry = interceptor[retry_start:retry_end]
if "Lokhttp3/Dispatcher;" in interceptor:
    raise SystemExit("ERROR: invalid OkHttp Dispatcher references remain in Yandex interceptor")
if interceptor.count("Lokhttp3/Request$Builder;-><init>(I)V") != 2:
    raise SystemExit("ERROR: expected two base-compatible Request.Builder(int) constructors")
if "Lokhttp3/Request$Builder;-><init>()V" in interceptor:
    raise SystemExit("ERROR: incompatible no-argument Request.Builder constructor remains")
if interceptor.count("Lokhttp3/Request$Builder;->url(Ljava/lang/String;)V") != 2:
    raise SystemExit("ERROR: Request.Builder.url must use the exact base void descriptor")
if interceptor.count("Lokhttp3/Request$Builder;->header(Ljava/lang/String;Ljava/lang/String;)V") != 9:
    raise SystemExit("ERROR: Request.Builder.header must use the exact base void descriptor")
if "Lokhttp3/Request$Builder;->build()Lokhttp3/Request;" in interceptor:
    raise SystemExit("ERROR: Request.Builder.build is absent in the embedded OkHttp ABI")
if interceptor.count("Lokhttp3/Request;-><init>(Lokhttp3/Request$Builder;)V") != 2:
    raise SystemExit("ERROR: expected two base-compatible Request(Builder) constructors")
if interceptor.count("Lokhttp3/Response$Builder;->build()Lokhttp3/Response;") != 1:
    raise SystemExit("ERROR: expected one valid Response.Builder.build call")
if "goto :decode_html" not in retry:
    raise SystemExit("Successful Yandex CAPTCHA-cookie retry does not rejoin the subscription parser")
if retry.find("goto :decode_html") < retry.rfind("if-nez v12, :captcha_error"):
    raise SystemExit("Yandex retry parser jump is placed before CAPTCHA checks")
print("Yandex fallback patched: base OkHttp ABI verified (Builder(int), url(String)V, header(String,String)V, Request(Builder)) and retry parser verified.")
