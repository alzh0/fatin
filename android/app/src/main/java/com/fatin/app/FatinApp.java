package com.fatin.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/** Shared helpers: lazily loads the on-device detector and posts scam alerts. */
public final class FatinApp {
    public static final String CHANNEL_ID = "fatin_alerts";
    private static volatile FatinEngine engine;

    private FatinApp() {}

    public static FatinEngine engine(Context ctx) {
        if (engine == null) {
            synchronized (FatinApp.class) {
                if (engine == null) {
                    engine = new FatinEngine(readAsset(ctx, "www/rules/fatin_rules.json"), readAsset(ctx, "www/model/fatin_model.json"));
                    loadContextModel(ctx.getApplicationContext(), engine);
                }
            }
        }
        return engine;
    }

    private static volatile FatinEngine.ProbSource txModel;
    private static volatile String txParams;

    /** Loads the on-device context model in the background (about a second). Until it is ready,
     *  or if this phone can't run it, the word model is used, so checks never wait or fail. */
    private static void loadContextModel(Context app, FatinEngine eng) {
        // Only builds made with -PcontextModel ship the model (and ONNX Runtime).
        try (InputStream probe = app.getAssets().open("tx/fatin_tx_params.json")) {
            // present
        } catch (Exception notShipped) {
            return;
        }
        new Thread(() -> TxLoader.load(app, eng), "fatin-tx-load").start();
    }

    /** Kept in its own class so builds without ONNX Runtime never load it. */
    private static final class TxLoader {
        static void load(Context app, FatinEngine eng) {
            try (InputStream vocab = app.getAssets().open("tx/fatin_vocab.txt")) {
                long t0 = System.currentTimeMillis();
                TxModel m = new TxModel(readBytes(app, "tx/fatin_tx.int8.onnx"), vocab);
                String prm = readAsset(app, "tx/fatin_tx_params.json");
                m.prob("warm up");
                FatinEngine.ProbSource src = m::prob;
                txParams = prm;
                txModel = src;
                eng.setContextModel(src, prm);
                android.util.Log.d("Fatin", "context model ready in " + (System.currentTimeMillis() - t0) + " ms");
            } catch (Throwable e) {
                android.util.Log.w("Fatin", "context model unavailable, using word model", e);
            }
        }
    }

    /** Scam probability from the context model, or -1 if it isn't loaded. */
    static float txProb(String text) {
        FatinEngine.ProbSource m = txModel;
        if (m == null) return -1f;
        try { return (float) m.prob(text); } catch (Exception e) { return -1f; }
    }

    static String txParams() { return txModel == null ? "" : txParams; }

    static byte[] readBytes(Context ctx, String path) throws java.io.IOException {
        try (InputStream in = ctx.getAssets().open(path)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[65536];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            return out.toByteArray();
        }
    }

    static String readAsset(Context ctx, String path) {
        try (InputStream in = ctx.getAssets().open(path)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            int n;
            while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
            return out.toString(StandardCharsets.UTF_8.name());
        } catch (Exception e) {
            throw new RuntimeException("Cannot read asset " + path, e);
        }
    }

    static void ensureChannel(Context ctx) {
        NotificationManager nm = ctx.getSystemService(NotificationManager.class);
        if (nm.getNotificationChannel(CHANNEL_ID) == null) {
            NotificationChannel ch = new NotificationChannel(CHANNEL_ID, ctx.getString(R.string.channel_name), NotificationManager.IMPORTANCE_HIGH);
            ch.setDescription(ctx.getString(R.string.channel_desc));
            ch.enableVibration(true);
            ch.enableLights(true);
            ch.setLightColor(Color.RED);
            nm.createNotificationChannel(ch);
        }
    }

    /** Posts a heads-up alert. Tapping it opens the full explanation in the app. */
    static void postAlert(Context ctx, String sourceLabel, String text, FatinEngine.Result r) {
        ensureChannel(ctx);
        boolean scam = "scam".equals(r.verdict);
        String title = scam ? "فَطِن: رسالة احتيال" : "فَطِن: رسالة مشبوهة";
        String reason = engine(ctx).topReasonAr(r);
        String body = (sourceLabel == null || sourceLabel.isEmpty() ? "" : "من " + sourceLabel + " · ")
                + (reason.isEmpty() ? "" : reason + " · ")
                + "درجة الخطر " + r.score + "/100. لا تضغط على أي رابط ولا تشارك أي رمز.";

        Intent open = new Intent(ctx, MainActivity.class)
                .setAction("com.fatin.app.SHOW")
                .putExtra(MainActivity.EXTRA_TEXT, text)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int id = (int) (System.currentTimeMillis() & 0x7fffffff);
        PendingIntent pi = PendingIntent.getActivity(ctx, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);

        Notification n = new Notification.Builder(ctx, CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_stat_fatin)
                .setColor(scam ? 0xFFB4302A : 0xFF9A5B00)
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body + "\n\n«" + truncate(text, 140) + "»"))
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setAutoCancel(true)
                .setContentIntent(pi)
                .build();
        ctx.getSystemService(NotificationManager.class).notify(id, n);
    }

    private static final java.util.LinkedHashMap<String, Long> RECENT = new java.util.LinkedHashMap<String, Long>() {
        @Override protected boolean removeEldestEntry(java.util.Map.Entry<String, Long> e) { return size() > 200; }
    };

    /** Same message can arrive twice (SMS broadcast + its notification, which may be cut short).
     *  Key on the first characters of the normalized text so both count once. The two copies arrive
     *  within seconds, so the window is short: the same words sent again later are a new message. */
    private static boolean firstTime(String text) {
        String n = FatinEngine.normalize(text).replaceAll("\\s+", " ").trim();
        String key = n.length() > 40 ? n.substring(0, 40) : n;
        long now = System.currentTimeMillis();
        synchronized (RECENT) {
            Long seen = RECENT.get(key);
            if (seen != null && now - seen < 20 * 1000) return false;
            RECENT.put(key, now);
            return true;
        }
    }

    /** Check a message that arrived automatically (SMS, notification) and alert if needed. */
    static void checkIncoming(Context ctx, String source, String text) {
        checkIncoming(ctx, source, text, false);
    }

    /** force=true skips the duplicate filter (used by the in-app "test an alert" buttons). */
    static void checkIncoming(Context ctx, String source, String text, boolean force) {
        checkIncoming(ctx, source, text, force, null, null);
    }

    /** channel and sender (number or name) feed the sender checks, which can only raise the risk. */
    static void checkIncoming(Context ctx, String source, String text, boolean force, String channel, String sender) {
        if (text == null) return;
        text = PINNED.matcher(text).replaceFirst("").trim();
        if (MEDIA_ONLY.matcher(text).matches()) return;
        if (text.length() < 12 && !FatinEngine.hasLink(text)) return;
        if (!force && !firstTime(text)) return;
        FatinEngine.Result r = engine(ctx).analyze(text, channel, sender);
        // Everyday chats: a "suspicious" score from wording alone, with no rule or link evidence,
        // is too weak to interrupt anyone. Count it as checked, but don't flag it.
        // Urgency on its own ("hurry, come quickly") is normal between friends, so it isn't evidence.
        if (!force && "suspicious".equals(r.verdict) && !hasEvidence(r)) r.verdict = "safe";
        FatinStats.record(ctx, source, r.verdict, r.score, text, true);
        // Diagnostic: app (no sender name), verdict, score, first rule and the first 20 characters only.
        String app = source == null ? "?" : source.replaceAll("\\s*\\(.*\\)\\s*", "");
        String head = text.length() > 20 ? text.substring(0, 20) : text;
        android.util.Log.d("Fatin", "bg check " + app + ": " + r.verdict + " " + r.score
                + (r.hits != null && !r.hits.isEmpty() ? " rule=" + r.hits.get(0).ruleId : "") + " text20=" + head);
        if (!"safe".equals(r.verdict)) postAlert(ctx, source, text, r);
        else if (engine(ctx).hasUncheckedLink(text)) postLinkNotice(ctx, source, text);
    }

    /** A calm heads-up, not a scam alert: tapping it opens the check in the app. */
    static void postLinkNotice(Context ctx, String sourceLabel, String text) {
        ensureChannel(ctx);
        String body = (sourceLabel == null || sourceLabel.isEmpty() ? "" : "من " + sourceLabel + " · ")
                + "في الرسالة رابط. افحصه في فَطِن قبل فتحه.";
        Intent open = new Intent(ctx, MainActivity.class)
                .setAction("com.fatin.app.SHOW")
                .putExtra(MainActivity.EXTRA_TEXT, text)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        int id = (int) (System.currentTimeMillis() & 0x7fffffff);
        PendingIntent pi = PendingIntent.getActivity(ctx, id, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(ctx, CHANNEL_ID)
                .setSmallIcon(R.drawable.ic_stat_fatin)
                .setColor(0xFF0D6B4E)
                .setContentTitle("فَطِن: افحص الرابط قبل فتحه")
                .setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body + "\n\n«" + truncate(text, 140) + "»"))
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setAutoCancel(true)
                .setContentIntent(pi)
                .build();
        ctx.getSystemService(NotificationManager.class).notify(id, n);
    }

    /** "📌 Pinned" style prefixes that WhatsApp adds to pinned-chat notifications. */
    private static final java.util.regex.Pattern PINNED = java.util.regex.Pattern.compile("^[\\p{So}\\p{Sk}\\p{Cs}\\p{Cf}\\p{P}\\s]*(Pinned|مثبتة|مثبّتة)\\s*[:：]?\\s*");
    /** Notifications that only say a photo, voice note, sticker, etc. was sent. */
    private static final java.util.regex.Pattern MEDIA_ONLY = java.util.regex.Pattern.compile(
            "^[\\p{So}\\p{Sk}\\p{Cs}\\p{Cf}\\p{P}\\s]*(sent (a|an) )?(photo|image|video|gif|sticker|voice message|audio|document|file|location|contact)s?[\\p{So}\\p{Sk}\\p{Cs}\\p{Cf}\\p{P}\\s]*$"
            + "|^[\\p{So}\\p{Sk}\\p{Cs}\\p{Cf}\\p{P}\\s]*(أرسل|ارسل|أرسلت|ارسلت)?\\s*(صورة|فيديو|ملصق|رسالة صوتية|مقطع صوتي|ملف|مستند|موقع|جهة اتصال)[\\p{So}\\p{Sk}\\p{Cs}\\p{Cf}\\p{P}\\s]*$",
            java.util.regex.Pattern.CASE_INSENSITIVE | java.util.regex.Pattern.UNICODE_CASE);

    /** True if a positive rule fired (a link, a request for codes, a fee, urgency, ...). */
    private static boolean hasEvidence(FatinEngine.Result r) {
        for (FatinEngine.Hit h : r.hits) if (h.weight > 0 && !"url_present".equals(h.ruleId) && !"urgency".equals(h.category)) return true;
        return false;
    }

    static String truncate(String s, int n) {
        return s.length() <= n ? s : s.substring(0, n) + "…";
    }
}
