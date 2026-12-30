package com.vlessforu.vpn.net;

import java.io.IOException;
import java.net.URLEncoder;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import okhttp3.Interceptor;
import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

/** Last-route subscription retrieval through Yandex Translate, with SmartCaptcha handling. */
public final class YandexTranslateInterceptor implements Interceptor {
    static final String USER_AGENT = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36";
    private static final Pattern PRE = Pattern.compile("<pre[^>]*>(.*?)</pre>", Pattern.CASE_INSENSITIVE | Pattern.DOTALL);

    /*
     * Keep this builder deliberately minimal. The app supplies its own OkHttp runtime,
     * whose exact version is not guaranteed to match the helper's compile-time jar.
     * Timeout overloads caused a binary linkage crash on device, so use only the
     * long-standing builder/interceptor surface and inherit OkHttp defaults.
     */
    public static OkHttpClient createClient() {
        return new OkHttpClient.Builder()
                .addInterceptor(new YandexTranslateInterceptor())
                .build();
    }

    @Override public Response intercept(Chain chain) throws IOException {
        Request original = chain.request();
        String target = original.url().toString();
        if (target.contains("translate.yandex.")) return chain.proceed(original);
        if (!(target.startsWith("http://") || target.startsWith("https://"))) throw new IOException("Yandex fallback requires an HTTP(S) subscription URL");
        String yandex = "https://translate.yandex.ru/translate?lang=en-ru&view=compact&url=" + URLEncoder.encode(target, "UTF-8");
        Request.Builder builder = original.newBuilder().url(yandex)
                .header("User-Agent", USER_AGENT)
                .header("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
                .header("Accept-Language", "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7");
        String cookies = YandexFallback.savedCookies();
        if (cookies != null && !cookies.isEmpty()) builder.header("Cookie", cookies);
        Response response = chain.proceed(builder.build());
        String html = response.body() == null ? "" : response.body().string();
        saveSetCookies(response);
        if (isCaptcha(response.code(), response.request().url().toString(), html)) {
            String captchaUrl = response.request().url().toString();
            response.close();
            if (!YandexFallback.solveCaptcha(captchaUrl, true)) throw new IOException("Yandex SmartCaptcha was not solved");
            Request retry = builder.header("Cookie", YandexFallback.savedCookies()).build();
            response = chain.proceed(retry);
            html = response.body() == null ? "" : response.body().string();
            saveSetCookies(response);
            if (isCaptcha(response.code(), response.request().url().toString(), html)) {
                response.close();
                throw new IOException("Yandex SmartCaptcha remains active after retry");
            }
        }
        if (!response.isSuccessful()) {
            int code = response.code();
            response.close();
            throw new IOException("Yandex Translate returned HTTP " + code);
        }
        String content = extract(html);
        if (!containsSupportedConfig(content)) {
            response.close();
            throw new IOException("Yandex Translate response did not contain supported subscription configs");
        }
        MediaType type = response.body() == null ? null : response.body().contentType();
        return response.newBuilder().body(ResponseBody.create(content, type)).build();
    }

    private static void saveSetCookies(Response response) {
        try {
            for (String value : response.headers("Set-Cookie")) {
                int end = value.indexOf(';');
                YandexFallback.saveCookies(value.substring(0, end >= 0 ? end : value.length()));
            }
        } catch (Throwable ignored) {}
    }

    private static boolean isCaptcha(int code, String url, String body) {
        String lower = (url + " " + body).toLowerCase();
        return code == 403 || lower.contains("smartcaptcha") || lower.contains("captcha.yandex") || lower.contains("showcaptcha");
    }

    private static String extract(String html) {
        if (html == null) return "";
        Matcher matcher = PRE.matcher(html);
        String value;
        if (matcher.find()) value = matcher.group(1);
        else if (!html.toLowerCase().contains("<html") && !html.toLowerCase().contains("<body")) value = html;
        else value = html.replaceAll("(?i)<br\\s*/?>", "\n").replaceAll("(?i)</p>", "\n").replaceAll("(?i)<p[^>]*>", "").replaceAll("<[^>]+>", "");
        return value.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"")
                .replace("&#39;", "'").replace("&apos;", "'").replace("&#x2F;", "/").replace("&#47;", "/").trim();
    }

    private static boolean containsSupportedConfig(String value) {
        String lower = value.toLowerCase();
        return lower.contains("vless://") || lower.contains("vmess://") || lower.contains("trojan://") ||
                lower.contains("ss://") || lower.contains("hysteria2://") || lower.contains("hy2://") || lower.contains("wireguard://");
    }
}
