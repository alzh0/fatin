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

    private synchronized Handler worker() {
        if (worker == null) {
            thread = new HandlerThread("fatin-detector");
            thread.start();
            worker = new Handler(thread.getLooper());
        }
        return worker;
    }

    @Override
    public void onListenerConnected() {
        worker().post(() -> FatinApp.engine(this)); // warm up (loads rules + model once)
    }

    @Override
    public synchronized void onListenerDisconnected() {
        // The system can unbind us (battery saving, app sleeping). Drop the dead thread and ask to come back.
        if (thread != null) thread.quitSafely();
        thread = null;
        worker = null;
        try {
            requestRebind(new android.content.ComponentName(this, FatinNotificationListener.class));
        } catch (Exception e) {
            Log.w(TAG, "rebind request failed", e);
        }
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null) return;
        if (getPackageName().equals(sbn.getPackageName())) return; // our own alerts
        Notification n = sbn.getNotification();
        if (n == null || (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0 || sbn.isOngoing()) return;

        final String text = extractText(n, sbn.getPackageName());
        if (text == null || text.trim().length() < MIN_LEN) {
            Log.d(TAG, "bg skip " + sbn.getPackageName() + ": no or short text (" + (text == null ? 0 : text.trim().length()) + " chars)");
            return;
        }
        // Same text AND same message time = the same message re-posted. A new message with the same words
        // (someone sends it again) has a new time, so it is checked again.
        String key = sbn.getPackageName() + "|" + messageTime(n) + "|" + text;
        long now = System.currentTimeMillis();
        synchronized (recent) {
            Long seen = recent.get(key);
            if (seen != null && now - seen < 10 * 60 * 1000) {
                Log.d(TAG, "bg skip " + sbn.getPackageName() + ": same message re-posted");
                return;
            }
            recent.put(key, now);
        }
        final String source = sourceLabel(sbn, n);
        final String channel = channelOf(sbn.getPackageName());
        final CharSequence title = n.extras == null ? null : n.extras.getCharSequence(Notification.EXTRA_TITLE);
        final String sender = title == null ? null : title.toString();
        worker().post(() -> {
            try {
                FatinApp.checkIncoming(this, source, text, false, channel, sender);
            } catch (Exception e) {
                Log.e(TAG, "detector failed", e);
            }
        });
    }

    /** Time of the newest message in a chat notification, else the notification's own time. */
    static long messageTime(Notification n) {
        Bundle ex = n.extras;
        Parcelable[] msgs = ex == null ? null : ex.getParcelableArray(Notification.EXTRA_MESSAGES);
        if (msgs != null && msgs.length > 0 && msgs[msgs.length - 1] instanceof Bundle) {
            long t = ((Bundle) msgs[msgs.length - 1]).getLong("time", 0);
            if (t > 0) return t;
        }
        return n.when;
    }

    /** Email apps whose notifications carry a subject + preview rather than a chat message. */
    static boolean isEmailApp(String pkg) {
        return pkg != null && (pkg.equals("com.google.android.gm") || pkg.startsWith("com.microsoft.office.outlook")
                || pkg.equals("com.yahoo.mobile.client.android.mail") || pkg.equals("com.samsung.android.email.provider")
                || pkg.equals("ch.protonmail.android") || pkg.equals("com.google.android.apps.inbox")
                || pkg.contains(".mail") || pkg.contains("email"));
    }

    /**
     * Pulls the message text out of a notification.
     *  - WhatsApp / Telegram / Google Messages use MessagingStyle: we take the newest message(s).
     *  - Gmail / Outlook put the subject in TEXT and "subject + preview" in BIG_TEXT; we use the longest
     *    version and, for email, prepend the subject so phishing subjects ("Your account is locked") count.
     *  - InboxStyle (several emails/messages in one notification) puts each line in TEXT_LINES.
     */
    static String extractText(Notification n, String pkg) {
        Bundle ex = n.extras;
        if (ex == null) return null;
        Parcelable[] msgs = ex.getParcelableArray(Notification.EXTRA_MESSAGES);
        if (msgs != null && msgs.length > 0) {
            // Newest message, plus the one before it when the sender split a scam over two bubbles.
            StringBuilder sb = new StringBuilder();
            for (int i = Math.max(0, msgs.length - 2); i < msgs.length; i++) {
                if (!(msgs[i] instanceof Bundle)) continue;
                CharSequence t = ((Bundle) msgs[i]).getCharSequence("text");
                if (t != null && t.length() > 0) { if (sb.length() > 0) sb.append('\n'); sb.append(t); }
            }
            if (sb.length() > 0) return sb.toString();
        }
        String best = longest(ex.getCharSequence(Notification.EXTRA_BIG_TEXT), ex.getCharSequence(Notification.EXTRA_TEXT));
        CharSequence[] lines = ex.getCharSequenceArray(Notification.EXTRA_TEXT_LINES);
        if ((best == null || best.length() < MIN_LEN) && lines != null && lines.length > 0) {
            CharSequence last = lines[lines.length - 1];
            best = last == null ? best : last.toString();
        }
        if (best == null) return null;
        if (isEmailApp(pkg)) {
            CharSequence subj = ex.getCharSequence(Notification.EXTRA_TITLE_BIG);
            if (subj != null && subj.length() > 0 && !best.contains(subj)) best = subj + "\n" + best;
        }
        return looksLikeSummary(best) ? null : best;
    }

    private static String longest(CharSequence a, CharSequence b) {
        if (a == null || a.length() == 0) return b == null ? null : b.toString();
        if (b == null || b.length() <= a.length()) return a.toString();
        return b.toString();
    }

    /** Skip "5 new messages" / "3 رسائل جديدة" style summaries: no message text to judge. */
    static boolean looksLikeSummary(String t) {
        String s = t.trim();
        return s.length() < 40 && s.matches("^[0-9\u0660-\u0669]+\\s*\\+?\\s*(new )?(messages?|emails?|رسائل|رسالة|رساله)( جديدة| جديده)?.*$");
    }

    /** Which kind of app a notification came from, for the sender checks (only ever raise the risk). */
    static String channelOf(String pkg) {
        if (pkg == null) return null;
        if (pkg.equals("com.whatsapp") || pkg.equals("com.whatsapp.w4b")) return "whatsapp";
        if (pkg.equals("com.samsung.android.messaging") || pkg.equals("com.google.android.apps.messaging")
                || pkg.equals("com.android.mms") || pkg.equals("com.android.messaging")) return "sms";
        return null;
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
