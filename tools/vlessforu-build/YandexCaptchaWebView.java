package com.vlessforu.vpn.net;

import android.annotation.SuppressLint;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.webkit.CookieManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/**
 * Silent SmartCaptcha session bootstrap, modeled on ProBel's headless WebView
 * flow. It never claims to solve visual challenges that require a human.
 */
public final class YandexCaptchaWebView {
    private static final String USER_AGENT =
        "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";

    private static final String SOLVER_JS =
        "(function(){try{" +
        "var cb=document.querySelector('.CheckboxCaptcha-Button,.SmartCaptcha-Button,.CheckboxCaptcha-Anchor,input[type=checkbox],[data-testid=checkbox-captcha]');" +
        "if(cb&&!cb.getAttribute('data-clicked')){cb.setAttribute('data-clicked','true');cb.click();}" +
        "var t=document.body?(document.body.innerText||document.body.textContent||''):'';" +
        "if(/vless:\\/\\/|vmess:\\/\\/|trojan:\\/\\/|ss:\\/\\/|hysteria2:\\/\\/|hy2:\\/\\//i.test(t))return 'CONFIGS_FOUND';" +
        "var c=!!cb||location.href.indexOf('showcaptcha')!==-1||location.href.indexOf('captcha.yandex')!==-1||location.href.indexOf('smartcaptcha')!==-1;" +
        "if(!c&&location.href.indexOf('translate.yandex')!==-1)return 'CLEAN_TRANSLATE';" +
        "return c?'CAPTCHA_PENDING':'READY';" +
        "}catch(e){return 'ERROR';}})();";

    private YandexCaptchaWebView() {}

    public static String solve(Context context, String url) {
        if (context == null || url == null || url.isEmpty()) return null;
        if (Looper.myLooper() == Looper.getMainLooper()) return null;

        final CountDownLatch latch = new CountDownLatch(1);
        final AtomicReference<String> result = new AtomicReference<>();
        final Handler handler = new Handler(Looper.getMainLooper());
        final Attempt attempt = new Attempt(context.getApplicationContext(), url, handler, latch, result);

        handler.post(attempt);
        try {
            latch.await(10, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        handler.post(new Runnable() {
            @Override public void run() {
                attempt.finish(null);
            }
        });
        return result.get();
    }

    private static final class Attempt implements Runnable {
        final Context context;
        final String url;
        final Handler handler;
        final CountDownLatch latch;
        final AtomicReference<String> result;
        WebView webView;
        boolean finished;

        Attempt(Context context, String url, Handler handler, CountDownLatch latch,
                AtomicReference<String> result) {
            this.context = context;
            this.url = url;
            this.handler = handler;
            this.latch = latch;
            this.result = result;
        }

        @SuppressLint("SetJavaScriptEnabled")
        @Override public void run() {
            try {
                CookieManager cookies = CookieManager.getInstance();
                cookies.setAcceptCookie(true);

                webView = new WebView(context);
                WebSettings settings = webView.getSettings();
                settings.setJavaScriptEnabled(true);
                settings.setDomStorageEnabled(true);
                settings.setUseWideViewPort(true);
                settings.setLoadWithOverviewMode(true);
                settings.setUserAgentString(USER_AGENT);
                settings.setCacheMode(WebSettings.LOAD_DEFAULT);

                webView.setWebViewClient(new WebViewClient() {
                    @Override public void onPageFinished(WebView view, String currentUrl) {
                        evaluate();
                    }

                    @Override public void doUpdateVisitedHistory(WebView view, String currentUrl,
                                                                  boolean isReload) {
                        evaluate();
                    }
                });

                webView.loadUrl(url);
                handler.postDelayed(new Runnable() {
                    @Override public void run() {
                        evaluate();
                    }
                }, 400L);
                handler.postDelayed(new Runnable() {
                    @Override public void run() {
                        finish(null);
                    }
                }, 8000L);
            } catch (Throwable ignored) {
                finish(null);
            }
        }

        void evaluate() {
            if (finished || webView == null) return;
            try {
                webView.evaluateJavascript(SOLVER_JS, value -> {
                    if (finished) return;
                    String status = value == null ? "" : value.replace("\\"", "").trim();
                    String cookie = collectCookies();
                    boolean validSession = cookie.contains("spravka=") || cookie.contains("yandexuid=");
                    boolean pagePassed = "CONFIGS_FOUND".equals(status) || "CLEAN_TRANSLATE".equals(status);
                    if (validSession && (pagePassed || !isCaptcha(webView.getUrl()))) {
                        finish(cookie);
                    } else {
                        handler.postDelayed(this::evaluate, 400L);
                    }
                });
            } catch (Throwable ignored) {
                handler.postDelayed(this::evaluate, 400L);
            }
        }

        String collectCookies() {
            CookieManager manager = CookieManager.getInstance();
            String[] domains = {
                "https://translate.yandex.ru",
                "https://translate.yandex.com",
                "https://yandex.ru",
                "https://yandex.com",
                "https://captcha.yandex.ru",
                "https://smartcaptcha.yandexcloud.net"
            };
            Map<String, String> merged = new LinkedHashMap<>();
            for (String domain : domains) {
                String value = manager.getCookie(domain);
                if (value == null) continue;
                for (String part : value.split(";")) {
                    String item = part.trim();
                    int equals = item.indexOf('=');
                    if (equals > 0) merged.put(item.substring(0, equals).trim(), item.substring(equals + 1).trim());
                }
            }
            StringBuilder out = new StringBuilder();
            for (Map.Entry<String, String> entry : merged.entrySet()) {
                if (out.length() > 0) out.append("; ");
                out.append(entry.getKey()).append('=').append(entry.getValue());
            }
            return out.toString();
        }

        boolean isCaptcha(String currentUrl) {
            if (currentUrl == null) return false;
            String value = currentUrl.toLowerCase();
            return value.contains("showcaptcha") || value.contains("captcha.yandex")
                || value.contains("smartcaptcha");
        }

        void finish(String cookie) {
            if (finished) return;
            finished = true;
            if (cookie != null && !cookie.isEmpty()) result.set(cookie);
            try {
                CookieManager.getInstance().flush();
                if (webView != null) {
                    webView.stopLoading();
                    webView.setWebViewClient(null);
                    webView.destroy();
                    webView = null;
                }
            } catch (Throwable ignored) {}
            latch.countDown();
        }
    }
}
