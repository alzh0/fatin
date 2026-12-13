package com.fatin.app;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.List;

/**
 * On-device protection stats: messages checked, scams/suspicious caught, and the latest
 * alerts. Stored only in this app's private SharedPreferences; never sent anywhere.
 */
public final class FatinStats {
    private static final String PREFS = "fatin_stats";
    private static final int MAX_ALERTS = 15;
    private static final String SEP = "\u001E"; // record separator
    private static final String FS = "\u001F";  // field separator

    private FatinStats() {}

    public static synchronized void record(Context ctx, String source, String verdict, int score, String text, boolean automatic) {
        SharedPreferences p = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        SharedPreferences.Editor e = p.edit();
        e.putInt("checked", p.getInt("checked", 0) + 1);
        if (automatic) e.putInt("auto_checked", p.getInt("auto_checked", 0) + 1);
        if ("scam".equals(verdict)) e.putInt("scam", p.getInt("scam", 0) + 1);
        if ("suspicious".equals(verdict)) e.putInt("suspicious", p.getInt("suspicious", 0) + 1);
        if (!"safe".equals(verdict)) {
            List<String> items = alerts(p);
            String snippet = FatinApp.truncate(text.replace(SEP, " ").replace(FS, " ").replace('\n', ' '), 90);
            items.add(0, System.currentTimeMillis() + FS + clean(source) + FS + verdict + FS + score + FS + snippet + FS + (automatic ? "1" : "0"));
            while (items.size() > MAX_ALERTS) items.remove(items.size() - 1);
            e.putString("alerts", String.join(SEP, items));
        }
        e.apply();
    }

    public static synchronized void reset(Context ctx) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().clear().apply();
    }

    private static String clean(String s) {
        return s == null ? "" : s.replace(SEP, " ").replace(FS, " ");
    }

    private static List<String> alerts(SharedPreferences p) {
        List<String> out = new ArrayList<>();
        String raw = p.getString("alerts", "");
        if (!raw.isEmpty()) for (String s : raw.split(SEP)) out.add(s);
        return out;
    }

    /** JSON for the web UI: {"checked":n,"auto_checked":n,"scam":n,"suspicious":n,"alerts":[{...}]} */
    public static synchronized String json(Context ctx) {
        SharedPreferences p = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        StringBuilder b = new StringBuilder("{");
        b.append("\"checked\":").append(p.getInt("checked", 0));
        b.append(",\"auto_checked\":").append(p.getInt("auto_checked", 0));
        b.append(",\"scam\":").append(p.getInt("scam", 0));
        b.append(",\"suspicious\":").append(p.getInt("suspicious", 0));
        b.append(",\"alerts\":[");
        List<String> items = alerts(p);
        for (int i = 0; i < items.size(); i++) {
            String[] f = items.get(i).split(FS, -1);
            if (f.length < 6) continue;
            if (b.charAt(b.length() - 1) == '}') b.append(',');
            b.append("{\"time\":").append(f[0])
                    .append(",\"source\":").append(q(f[1]))
                    .append(",\"verdict\":").append(q(f[2]))
                    .append(",\"score\":").append(f[3])
                    .append(",\"text\":").append(q(f[4]))
                    .append(",\"auto\":").append("1".equals(f[5]))
                    .append('}');
        }
        return b.append("]}").toString();
    }

    private static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            switch (c) {
                case '"': b.append("\\\""); break;
                case '\\': b.append("\\\\"); break;
                case '\n': b.append("\\n"); break;
                case '\r': b.append("\\r"); break;
                case '\t': b.append("\\t"); break;
                default:
                    if (c < 0x20) b.append(String.format("\\u%04x", (int) c)); else b.append(c);
            }
        }
        return b.append('"').toString();
    }
}
