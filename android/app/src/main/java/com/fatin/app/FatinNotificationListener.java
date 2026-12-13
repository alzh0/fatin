package com.fatin.app;

import android.app.Notification;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Parcelable;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import android.util.Log;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Watches incoming notifications (SMS, WhatsApp, Telegram, email...) and runs the
 * فَطِن detector on their text, entirely on the phone. Nothing is stored or sent.
 * The user enables it once in Settings > Notification access.
 */
public class FatinNotificationListener extends NotificationListenerService {
    private static final String TAG = "Fatin";
    private static final int MIN_LEN = 12;
    private HandlerThread thread;
    private Handler worker;

    /** Recently checked texts, so a message updated/re-posted is not alerted twice. */
    private final Map<String, Long> recent = new LinkedHashMap<String, Long>() {
        @Override protected boolean removeEldestEntry(Map.Entry<String, Long> e) { return size() > 100; }
    };

    @Override
    public void onListenerConnected() {
        thread = new HandlerThread("fatin-detector");
        thread.start();
        worker = new Handler(thread.getLooper());
        worker.post(() -> FatinApp.engine(this)); // warm up (loads rules + model once)
    }

    @Override
    public void onListenerDisconnected() {
        if (thread != null) thread.quitSafely();
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (worker == null || sbn == null) return;
        if (getPackageName().equals(sbn.getPackageName())) return; // our own alerts
        Notification n = sbn.getNotification();
        if (n == null || (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0 || sbn.isOngoing()) return;

        final String text = extractText(n);
        if (text == null || text.trim().length() < MIN_LEN) return;
        String key = sbn.getPackageName() + "|" + text;
        long now = System.currentTimeMillis();
        synchronized (recent) {
            Long seen = recent.get(key);
            if (seen != null && now - seen < 10 * 60 * 1000) return;
            recent.put(key, now);
        }
        final String source = sourceLabel(sbn, n);
        worker.post(() -> {
            try {
                FatinEngine.Result r = FatinApp.engine(this).analyze(text);
                Log.d(TAG, "checked notification from " + sbn.getPackageName() + ": " + r.verdict + " " + r.score);
                if (!"safe".equals(r.verdict)) FatinApp.postAlert(this, source, text, r);
            } catch (Exception e) {
                Log.e(TAG, "detector failed", e);
            }
        });
    }

    /** Pulls the message body out of a notification (handles MessagingStyle used by SMS/WhatsApp). */
    static String extractText(Notification n) {
        Bundle ex = n.extras;
        if (ex == null) return null;
        Parcelable[] msgs = ex.getParcelableArray(Notification.EXTRA_MESSAGES);
        if (msgs != null && msgs.length > 0) {
            Parcelable last = msgs[msgs.length - 1];
            if (last instanceof Bundle) {
                CharSequence t = ((Bundle) last).getCharSequence("text");
                if (t != null) return t.toString();
            }
        }
        CharSequence big = ex.getCharSequence(Notification.EXTRA_BIG_TEXT);
        if (big != null && big.length() > 0) return big.toString();
        CharSequence t = ex.getCharSequence(Notification.EXTRA_TEXT);
        return t == null ? null : t.toString();
    }

    private String sourceLabel(StatusBarNotification sbn, Notification n) {
        String app;
        try {
            PackageManager pm = getPackageManager();
            ApplicationInfo ai = pm.getApplicationInfo(sbn.getPackageName(), 0);
            app = pm.getApplicationLabel(ai).toString();
        } catch (Exception e) {
            app = sbn.getPackageName();
        }
        CharSequence title = n.extras == null ? null : n.extras.getCharSequence(Notification.EXTRA_TITLE);
        return title == null ? app : app + " (" + title + ")";
    }
}
