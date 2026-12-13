package com.fatin.app;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.os.Parcelable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Link guard: when the user sets «فَطِن» as the default browser, every tapped link comes here
 * first. We check the link on the phone (link rules only: shorteners, look-alike domains, IP
 * hosts, punycode, suspicious TLDs, official domains), explain the result in Arabic, and then
 * let the user continue to their real browser. Safe links open right away.
 */
public class LinkGuardActivity extends Activity {
    private Uri uri;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        uri = getIntent() == null ? null : getIntent().getData();
        if (uri == null) { finish(); return; }

        String url = uri.toString();
        FatinEngine engine = FatinApp.engine(this);
        List<FatinEngine.Hit> hits = engine.analyzeRules(url);
        List<FatinEngine.Hit> linkHits = new ArrayList<>();
        boolean official = false;
        for (FatinEngine.Hit h : hits) {
            if (h.ruleId.startsWith("url_") || h.ruleId.startsWith("combo_") || h.ruleId.equals("obfuscated_link")) linkHits.add(h);
            if (h.ruleId.equals("url_official")) official = true;
        }
        int score = (int) Math.rint(Math.max(0, Math.min(100, FatinEngine.ruleScore(linkHits))));
        String verdict = score >= 65 ? "scam" : score >= 35 ? "suspicious" : "safe";
        FatinStats.record(this, "رابط", verdict, score, url, true);

        if ("safe".equals(verdict)) { openInBrowser(); return; }
        setContentView(buildView(url, verdict, score, linkHits, official));
    }

    private View buildView(String url, String verdict, int score, List<FatinEngine.Hit> hits, boolean official) {
        boolean scam = "scam".equals(verdict);
        boolean dark = (getResources().getConfiguration().uiMode & android.content.res.Configuration.UI_MODE_NIGHT_MASK)
                == android.content.res.Configuration.UI_MODE_NIGHT_YES;
        int bg = dark ? 0xFF0A1F17 : 0xFFF4F6F4, card = dark ? 0xFF10291F : Color.WHITE, line = dark ? 0xFF234A3A : 0xFFDCE3DF;
        int ink = dark ? 0xFFE9F2ED : 0xFF14241D, ink2 = dark ? 0xFFB7CBC0 : 0xFF46554E;
        int accent = scam ? (dark ? 0xFFF0827A : 0xFFB4302A) : (dark ? 0xFFE3AA55 : 0xFF9A5B00);
        float d = getResources().getDisplayMetrics().density;

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        root.setBackgroundColor(bg);
        int pad = (int) (24 * d);
        root.setPadding(pad, (int) (48 * d), pad, pad);

        TextView title = text(scam ? "رابط احتيال على الأغلب" : "رابط مشبوه", 22, accent, true);
        root.addView(title);
        root.addView(text("فحصه «فَطِن» على جهازك قبل فتحه · درجة الخطر " + score + "/100", 15, ink2, false));

        TextView link = text(url, 15, ink, false);
        link.setTextDirection(View.TEXT_DIRECTION_LTR);
        GradientDrawable box = new GradientDrawable();
        box.setColor(card); box.setCornerRadius(12 * d); box.setStroke((int) d, line);
        link.setBackground(box);
        link.setPadding(pad / 2, pad / 2, pad / 2, pad / 2);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.setMargins(0, (int) (20 * d), 0, (int) (16 * d));
        root.addView(link, lp);

        root.addView(text("لماذا؟", 17, ink, true));
        Set<String> reasons = new LinkedHashSet<>();
        for (FatinEngine.Hit h : hits) {
            if (h.weight <= 0 || h.ruleId.equals("url_present")) continue; // "contains a link" says nothing here
            String r = h.reasonAr != null && !h.reasonAr.isEmpty() ? h.reasonAr : h.reason;
            if (r != null && !r.isEmpty()) reasons.add(r);
        }
        for (String r : reasons) root.addView(text("• " + r, 16, ink, false));
        root.addView(text("\nلا تُدخل كلمة مرور أو بيانات بطاقة أو رمز تحقق في هذه الصفحة. إذا كانت الرسالة من جهة تعرفها، افتح تطبيقها الرسمي بدلاً من الرابط.", 15, ink2, false));

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(-1, -2);
        rowLp.setMargins(0, (int) (28 * d), 0, 0);
        Button back = button("رجوع (آمن)", dark ? 0xFF5FD0A3 : 0xFF0D6B4E, dark ? 0xFF05241A : Color.WHITE, d);
        back.setOnClickListener(v -> finish());
        Button open = button("افتح على أي حال", dark ? 0xFF163428 : 0xFFEEF2EF, ink2, d);
        open.setOnClickListener(v -> openInBrowser());
        LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(0, (int) (52 * d), 1f);
        bl.setMarginEnd((int) (10 * d));
        row.addView(back, bl);
        row.addView(open, new LinearLayout.LayoutParams(0, (int) (52 * d), 1f));
        root.addView(row, rowLp);
        return root;
    }

    private TextView text(String s, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setLineSpacing(0, 1.4f);
        t.setGravity(Gravity.START);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, 6, 0, 6);
        return t;
    }

    private Button button(String s, int bg, int fg, float d) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextColor(fg);
        GradientDrawable g = new GradientDrawable();
        g.setColor(bg); g.setCornerRadius(10 * d);
        b.setBackground(g);
        return b;
    }

    /** Hands the link to a real browser (never back to us). */
    private static final String[] KNOWN_BROWSERS = {
            "com.android.chrome", "com.sec.android.app.sbrowser", "org.mozilla.firefox",
            "com.microsoft.emmx", "com.brave.browser", "com.opera.browser"};

    /** Last resort: open the link directly in the first installed well-known browser. */
    private void openKnownBrowser() {
        for (String pkg : KNOWN_BROWSERS) {
            try {
                Intent v = new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE)
                        .setPackage(pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(v);
                return;
            } catch (Exception ignored) { }
        }
        android.util.Log.e("Fatin", "no browser installed for " + uri);
    }

    private void openInBrowser() {
        Intent view = new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE);
        PackageManager pm = getPackageManager();
        List<ResolveInfo> all = pm.queryIntentActivities(view, PackageManager.MATCH_ALL);
        List<ResolveInfo> browsers = new ArrayList<>();
        for (ResolveInfo ri : all) if (!getPackageName().equals(ri.activityInfo.packageName)) browsers.add(ri);
        try {
            if (browsers.isEmpty()) {
                openKnownBrowser();
            } else if (browsers.size() == 1 || hasPreferred(browsers)) {
                ResolveInfo pick = hasPreferred(browsers) ? preferred(browsers) : browsers.get(0);
                view.setComponent(new ComponentName(pick.activityInfo.packageName, pick.activityInfo.name));
                view.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(view);
            } else {
                Intent chooser = Intent.createChooser(view, "افتح الرابط باستخدام");
                chooser.putExtra(Intent.EXTRA_EXCLUDE_COMPONENTS,
                        new Parcelable[]{new ComponentName(this, LinkGuardActivity.class)});
                chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(chooser);
            }
        } catch (Exception e) {
            android.util.Log.e("Fatin", "browser hand-off failed, trying known browsers", e);
            openKnownBrowser();
        }
        finish();
    }

    private static final String[] PREFERRED = {"com.android.chrome", "com.sec.android.app.sbrowser", "org.mozilla.firefox", "com.microsoft.emmx"};

    private static boolean hasPreferred(List<ResolveInfo> list) { return preferred(list) != null; }

    private static ResolveInfo preferred(List<ResolveInfo> list) {
        for (String p : PREFERRED) for (ResolveInfo ri : list) if (p.equals(ri.activityInfo.packageName)) return ri;
        return null;
    }
}
