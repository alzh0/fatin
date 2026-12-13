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
                }
            }
        }
        return engine;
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
        String title = scam ? "⚠️ فَطِن: رسالة احتيال" : "⚠️ فَطِن: رسالة مشبوهة";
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
                .setColor(scam ? 0xFFEF4444 : 0xFFF5A524)
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(new Notification.BigTextStyle().bigText(body + "\n\n«" + truncate(text, 140) + "»"))
                .setCategory(Notification.CATEGORY_MESSAGE)
                .setAutoCancel(true)
                .setContentIntent(pi)
                .build();
        ctx.getSystemService(NotificationManager.class).notify(id, n);
    }

    static String truncate(String s, int n) {
        return s.length() <= n ? s : s.substring(0, n) + "…";
    }
}
