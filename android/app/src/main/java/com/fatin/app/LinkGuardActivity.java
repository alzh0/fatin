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
        int accent = scam ? 0xFFEF4444 : 0xFFF5A524;
        float d = getResources().getDisplayMetrics().density;

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        root.setBackgroundColor(0xFF0B1020);
        int pad = (int) (24 * d);
        root.setPadding(pad, (int) (48 * d), pad, pad);

        TextView title = text(scam ? "⚠️ رابط احتيال على الأغلب" : "⚠️ رابط مشبوه", 24, accent, true);
        root.addView(title);
        root.addView(text("فحصه «فَطِن» على جهازك قبل فتحه · درجة الخطر " + score + "/100", 14, 0xFF9AA4BF, false));

        TextView link = text(url, 15, Color.WHITE, false);
        link.setTextDirection(View.TEXT_DIRECTION_LTR);
        GradientDrawable box = new GradientDrawable();
        box.setColor(0xFF161D33); box.setCornerRadius(12 * d); box.setStroke((int) d, 0x33FFFFFF);
        link.setBackground(box);
        link.setPadding(pad / 2, pad / 2, pad / 2, pad / 2);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
        lp.setMargins(0, (int) (20 * d), 0, (int) (16 * d));
        root.addView(link, lp);

        root.addView(text("لماذا؟", 16, Color.WHITE, true));
        Set<String> reasons = new LinkedHashSet<>();
        for (FatinEngine.Hit h : hits) {
            if (h.weight <= 0 || h.ruleId.equals("url_present")) continue; // "contains a link" says nothing here
            String r = h.reasonAr != null && !h.reasonAr.isEmpty() ? h.reasonAr : h.reason;
            if (r != null && !r.isEmpty()) reasons.add(r);
        }
        for (String r : reasons) root.addView(text("• " + r, 15, 0xFFE6E9F2, false));
        root.addView(text("\nلا تُدخل كلمة مرور أو بيانات بطاقة أو رمز تحقق في هذه الصفحة. إذا كانت الرسالة من جهة تعرفها، افتح تطبيقها الرسمي بدلاً من الرابط.", 14, 0xFF9AA4BF, false));

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams rowLp = new LinearLayout.LayoutParams(-1, -2);
        rowLp.setMargins(0, (int) (28 * d), 0, 0);
        Button back = button("رجوع (آمن)", accent, Color.WHITE, d);
        back.setOnClickListener(v -> finish());
        Button open = button("افتح على أي حال", 0xFF161D33, 0xFF9AA4BF, d);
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
        t.setLineSpacing(0, 1.25f);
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
        g.setColor(bg); g.setCornerRadius(12 * d);
        b.setBackground(g);
        return b;
    }

    /** Hands the link to a real browser (never back to us). */
    private void openInBrowser() {
        Intent view = new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE);
        PackageManager pm = getPackageManager();
        List<ResolveInfo> all = pm.queryIntentActivities(view, PackageManager.MATCH_ALL);
        List<ResolveInfo> browsers = new ArrayList<>();
        for (ResolveInfo ri : all) if (!getPackageName().equals(ri.activityInfo.packageName)) browsers.add(ri);
        try {
            if (browsers.size() == 1 || hasPreferred(browsers)) {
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
            android.util.Log.e("Fatin", "no browser", e);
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
