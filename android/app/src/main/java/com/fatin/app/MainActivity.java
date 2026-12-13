package com.fatin.app;

import android.Manifest;
import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.InputStream;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

/**
 * Hosts the فَطِن UI (the same HTML/JS as the web app, bundled in the APK) and
 * exposes a small bridge so the page can turn on automatic protection.
 * Pages are served from a fake https origin mapped to APK assets, so the app
 * works with no network at all.
 */
public class MainActivity extends Activity {
    public static final String EXTRA_TEXT = "fatin_text";
    private static final String ORIGIN = "https://fatin.local/";
    private WebView web;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        web.setBackgroundColor(getColor(R.color.bg)); // no white flash in dark mode
        setContentView(web);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        web.setWebViewClient(new AssetClient());
        web.addJavascriptInterface(new Bridge(), "FatinAndroid");
        web.loadUrl(urlFor(incomingText(getIntent())));
        FatinApp.ensureChannel(this);
        java.util.List<String> need = new java.util.ArrayList<>();
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            need.add(Manifest.permission.POST_NOTIFICATIONS);
        if (checkSelfPermission(Manifest.permission.RECEIVE_SMS) != PackageManager.PERMISSION_GRANTED)
            need.add(Manifest.permission.RECEIVE_SMS); // read incoming SMS in full (demo build; restricted on Google Play)
        if (!need.isEmpty()) requestPermissions(need.toArray(new String[0]), 1);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        String t = incomingText(intent);
        if (t != null) web.loadUrl(urlFor(t));
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (web != null) web.evaluateJavascript("window.fatinNativeChanged && window.fatinNativeChanged()", null);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack(); else super.onBackPressed();
    }

    private static String incomingText(Intent i) {
        if (i == null) return null;
        if (i.hasExtra(EXTRA_TEXT)) return i.getStringExtra(EXTRA_TEXT);
        if (Intent.ACTION_SEND.equals(i.getAction())) return i.getStringExtra(Intent.EXTRA_TEXT);
        if (Intent.ACTION_PROCESS_TEXT.equals(i.getAction())) {
            CharSequence cs = i.getCharSequenceExtra(Intent.EXTRA_PROCESS_TEXT);
            return cs == null ? null : cs.toString();
        }
        return null;
    }

    private static String urlFor(String text) {
        String u = ORIGIN + "index.html";
        if (text != null && !text.isEmpty()) {
            try {
                u += "?text=" + URLEncoder.encode(text, "UTF-8");
            } catch (Exception ignored) { }
        }
        return u;
    }

    boolean listenerEnabled() {
        String flat = Settings.Secure.getString(getContentResolver(), "enabled_notification_listeners");
        ComponentName me = new ComponentName(this, FatinNotificationListener.class);
        return flat != null && flat.contains(me.flattenToString());
    }

    /** Serves https://fatin.local/* from assets/www/* — no network involved. */
    private class AssetClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
            Uri u = req.getUrl();
            if (!"fatin.local".equals(u.getHost())) {
                return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked", null, null); // offline by design
            }
            String path = u.getPath();
            if (path == null || path.equals("/") || path.isEmpty()) path = "/index.html";
            try {
                InputStream in = getAssets().open("www" + path);
                return new WebResourceResponse(mime(path), "utf-8", in);
            } catch (Exception e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", null, null);
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
            return !"fatin.local".equals(req.getUrl().getHost()); // never open external links
        }
    }

    private static String mime(String p) {
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".js")) return "application/javascript";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".json") || p.endsWith(".webmanifest")) return "application/json";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".png")) return "image/png";
        return "application/octet-stream";
    }

    /** window.FatinAndroid.* — called from js/app.js */
    private class Bridge {
        /** The page picked light or dark: match the status and navigation bars to it. */
        @JavascriptInterface
        public void setDarkBars(boolean dark) {
            runOnUiThread(() -> {
                android.view.Window w = getWindow();
                w.setStatusBarColor(dark ? 0xFF10291F : 0xFFFFFFFF);
                w.setNavigationBarColor(dark ? 0xFF0A1F17 : 0xFFF4F6F4);
                web.setBackgroundColor(dark ? 0xFF0A1F17 : 0xFFF4F6F4);
                int f = w.getDecorView().getSystemUiVisibility();
                int light = android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | android.view.View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
                w.getDecorView().setSystemUiVisibility(dark ? (f & ~light) : (f | light));
            });
        }

        @JavascriptInterface
        public boolean isProtectionOn() { return listenerEnabled(); }

        @JavascriptInterface
        public boolean isSmsOn() { return checkSelfPermission(Manifest.permission.RECEIVE_SMS) == PackageManager.PERMISSION_GRANTED; }

        @JavascriptInterface
        public void openProtectionSettings() {
            runOnUiThread(() -> startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)));
        }

        @JavascriptInterface
        public String getStats() { return FatinStats.json(MainActivity.this); }

        @JavascriptInterface
        public void recordManual(String verdict, int score, String text) {
            FatinStats.record(MainActivity.this, "فحص يدوي", verdict, score, text, false);
        }

        @JavascriptInterface
        public void resetStats() { FatinStats.reset(MainActivity.this); }

        /** Demo helper: pretend a message arrived; alert after a short delay, exactly like a real one. */
        @JavascriptInterface
        public void simulateIncoming(String text) {
            simulateFrom("رسائل (تجربة)", text);
        }

        /** Opens Default apps so the user can pick «فَطِن» as browser (link guard). */
        @JavascriptInterface
        public boolean isLinkGuardOn() {
            int st = getPackageManager().getComponentEnabledSetting(new ComponentName(MainActivity.this, LinkGuardActivity.class));
            return st == PackageManager.COMPONENT_ENABLED_STATE_ENABLED;
        }

        /** The link guard only handles links after the user turns it on here; off by default. */
        @JavascriptInterface
        public void setLinkGuard(boolean on) {
            getPackageManager().setComponentEnabledSetting(
                    new ComponentName(MainActivity.this, LinkGuardActivity.class),
                    on ? PackageManager.COMPONENT_ENABLED_STATE_ENABLED : PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                    PackageManager.DONT_KILL_APP);
            if (on) runOnUiThread(this::openLinkGuardSettings);
        }

        @JavascriptInterface
        public void openLinkGuardSettings() {
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS));
            } catch (Exception e) {
                startActivity(new Intent(Settings.ACTION_SETTINGS));
            }
        }

        /** Demo: pretend a message arrived from SMS / WhatsApp / email, 3 seconds from now. */
        @JavascriptInterface
        public void simulateFrom(String source, String text) {
            new Handler(Looper.getMainLooper()).postDelayed(() -> new Thread(() ->
                    FatinApp.checkIncoming(MainActivity.this, source, text, true)
            ).start(), 3000);
        }
    }
}
