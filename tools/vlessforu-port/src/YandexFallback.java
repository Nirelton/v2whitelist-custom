package com.vlessforu.vpn.net;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.ContextThemeWrapper;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import java.lang.ref.WeakReference;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** Yandex SmartCaptcha session bootstrap for the subscription fallback route. */
public final class YandexFallback {
    private static final String TAG = "VFU-YANDEX";
    private static volatile Context appContext;
    private static volatile WeakReference<Activity> currentActivity = new WeakReference<>(null);
    private static final String PREFS = "vfu_yandex_session";
    private static final String COOKIE_KEY = "cookies";
    private static final String SOLVER_JS = "(function(){try{var cb=document.querySelector('.CheckboxCaptcha-Button,.SmartCaptcha-Button,.CheckboxCaptcha-Anchor,input[type=checkbox],[data-testid=checkbox-captcha]');if(cb&&!cb.getAttribute('data-clicked')){cb.setAttribute('data-clicked','true');cb.click();}var t=document.body?(document.body.innerText||document.body.textContent||''):'';if(/(vless|vmess|trojan|ss|hysteria2|hy2):\\\\/\\\\//i.test(t))return 'CONFIGS_FOUND';var c=!!cb||location.href.indexOf('showcaptcha')!==-1||location.href.indexOf('captcha.yandex')!==-1;if(!c&&location.href.indexOf('translate.yandex')!==-1)return 'CLEAN_TRANSLATE';return c?'CAPTCHA_PENDING':'READY';}catch(e){return 'ERROR';}})();";
    private YandexFallback() {}

    /** Non-blocking startup diagnostics. A failed self-test is logged, never fatal to app startup. */
    public static void startupSelfTest() {
        try {
            String result = YandexTranslateInterceptor.startupSelfTest();
            if ("OK".equals(result)) Log.i(TAG, "YFU_YANDEX_SELFTEST_OK");
            else Log.e(TAG, "YFU_YANDEX_SELFTEST_FAIL " + result);
        } catch (Throwable t) {
            Log.e(TAG, "YFU_YANDEX_SELFTEST_FAIL " + t.getClass().getName(), t);
        }
    }

    public static void setApplicationContext(Context context) {
        if (context != null) appContext = context.getApplicationContext();
    }

    public static void attachActivity(Activity activity) {
        if (activity == null) return;
        appContext = activity.getApplicationContext();
        currentActivity = new WeakReference<>(activity);
    }

    public static void detachActivity(Activity activity) {
        Activity active = currentActivity.get();
        if (active == activity) currentActivity = new WeakReference<>(null);
        if (activity != null && appContext == null) appContext = activity.getApplicationContext();
    }

    static String savedCookies() {
        Context c = appContext;
        return c == null ? "" : c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(COOKIE_KEY, "");
    }

    static void saveCookies(String incoming) {
        if (incoming == null || incoming.trim().isEmpty()) return;
        Context c = appContext;
        if (c == null) return;
        java.util.LinkedHashMap<String, String> map = new java.util.LinkedHashMap<>();
        putCookies(map, savedCookies());
        putCookies(map, incoming);
        StringBuilder out = new StringBuilder();
        for (java.util.Map.Entry<String, String> e : map.entrySet()) {
            if (out.length() > 0) out.append("; ");
            out.append(e.getKey()).append('=').append(e.getValue());
        }
        c.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(COOKIE_KEY, out.toString()).apply();
    }

    private static void putCookies(java.util.Map<String, String> map, String raw) {
        if (raw == null) return;
        for (String part : raw.split(";")) {
            String p = part.trim();
            int eq = p.indexOf('=');
            if (eq > 0) map.put(p.substring(0, eq).trim(), p.substring(eq + 1).trim());
        }
    }

    static boolean solveCaptcha(final String url, final boolean allowInteractive) {
        final Context base = appContext;
        if (base == null || url == null || url.isEmpty()) return false;
        final CountDownLatch done = new CountDownLatch(1);
        final AtomicBoolean solved = new AtomicBoolean(false);
        final Handler main = new Handler(Looper.getMainLooper());
        final WebView[] web = new WebView[1];
        final AlertDialog[] dialog = new AlertDialog[1];
        final Runnable[] poll = new Runnable[1];

        main.post(() -> {
            try {
                Activity activity = currentActivity.get();
                boolean canShow = allowInteractive && activity != null && !activity.isFinishing() && !activity.isDestroyed();
                Context viewContext = canShow ? activity : new ContextThemeWrapper(base, android.R.style.Theme_Material_Light_NoActionBar);
                CookieManager cm = CookieManager.getInstance();
                cm.setAcceptCookie(true);
                String existing = savedCookies();
                if (!existing.isEmpty()) {
                    for (String part : existing.split(";")) {
                        String p = part.trim();
                        if (!p.isEmpty()) {
                            cm.setCookie("https://translate.yandex.ru", p);
                            cm.setCookie("https://yandex.ru", p);
                        }
                    }
                }
                WebView w = new WebView(viewContext);
                web[0] = w;
                w.setVisibility(canShow ? WebView.VISIBLE : WebView.INVISIBLE);
                w.getSettings().setJavaScriptEnabled(true);
                w.getSettings().setDomStorageEnabled(true);
                w.getSettings().setUseWideViewPort(true);
                w.getSettings().setLoadWithOverviewMode(true);
                w.getSettings().setCacheMode(WebSettings.LOAD_DEFAULT);
                w.getSettings().setUserAgentString(YandexTranslateInterceptor.USER_AGENT);
                w.setWebViewClient(new WebViewClient() {
                    @Override public void onPageFinished(WebView view, String currentUrl) {
                        view.evaluateJavascript(SOLVER_JS, value -> checkSolved(currentUrl, value, solved, done));
                    }
                    @Override public void doUpdateVisitedHistory(WebView view, String currentUrl, boolean isReload) {
                        checkCookies(currentUrl, solved, done);
                    }
                });
                poll[0] = new Runnable() {
                    @Override public void run() {
                        if (done.getCount() == 0 || web[0] == null) return;
                        web[0].evaluateJavascript(SOLVER_JS, value -> checkSolved(web[0] == null ? null : web[0].getUrl(), value, solved, done));
                        main.postDelayed(this, 450L);
                    }
                };
                main.postDelayed(poll[0], 450L);
                if (canShow) {
                    FrameLayout frame = new FrameLayout(activity);
                    int pad = (int) (10 * activity.getResources().getDisplayMetrics().density);
                    frame.setPadding(pad, pad, pad, pad);
                    frame.addView(w, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (430 * activity.getResources().getDisplayMetrics().density)));
                    dialog[0] = new AlertDialog.Builder(activity)
                            .setTitle("Проверка Яндекса")
                            .setMessage("Подтвердите проверку, чтобы продолжить обновление подписки.")
                            .setView(frame)
                            .setNegativeButton("Отмена", (d, which) -> done.countDown())
                            .create();
                    dialog[0].setOnCancelListener(d -> done.countDown());
                    dialog[0].show();
                }
                w.loadUrl(url);
            } catch (Throwable t) {
                done.countDown();
            }
        });

        try {
            Activity active = currentActivity.get();
            long timeout = allowInteractive && active != null && !active.isFinishing() && !active.isDestroyed() ? 60000L : 9000L;
            return done.await(timeout, TimeUnit.MILLISECONDS) && solved.get();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } finally {
            main.post(() -> {
                if (poll[0] != null) main.removeCallbacks(poll[0]);
                try { if (dialog[0] != null) dialog[0].dismiss(); } catch (Throwable ignored) {}
                try { if (web[0] != null) { web[0].stopLoading(); web[0].destroy(); } } catch (Throwable ignored) {}
            });
        }
    }

    private static void checkSolved(String url, String jsResult, AtomicBoolean solved, CountDownLatch done) {
        String value = jsResult == null ? "" : jsResult.replace("\\\"", "").replace("\"", "");
        String cookies = allCookies();
        if ("CONFIGS_FOUND".equals(value) || "CLEAN_TRANSLATE".equals(value) || isSolved(url, cookies)) {
            saveCookies(cookies);
            solved.set(true);
            done.countDown();
        }
    }

    private static void checkCookies(String url, AtomicBoolean solved, CountDownLatch done) {
        String cookies = allCookies();
        if (isSolved(url, cookies)) {
            saveCookies(cookies);
            solved.set(true);
            done.countDown();
        }
    }

    private static String allCookies() {
        CookieManager cm = CookieManager.getInstance();
        StringBuilder out = new StringBuilder();
        String[] domains = {"https://translate.yandex.ru", "https://yandex.ru", "https://captcha.yandex.ru", "https://smartcaptcha.yandexcloud.net", "https://yandex.com"};
        for (String domain : domains) {
            String value = cm.getCookie(domain);
            if (value != null && !value.isEmpty()) {
                if (out.length() > 0) out.append("; ");
                out.append(value);
            }
        }
        return out.toString();
    }

    private static boolean isSolved(String url, String cookies) {
        if (cookies == null) return false;
        String lower = url == null ? "" : url.toLowerCase();
        boolean captcha = lower.contains("showcaptcha") || lower.contains("captcha.yandex") || lower.contains("smartcaptcha");
        return cookies.contains("spravka=") || (!captcha && (lower.contains("translate.yandex") || lower.contains("yandex.ru")) && cookies.contains("yandexuid="));
    }
}
