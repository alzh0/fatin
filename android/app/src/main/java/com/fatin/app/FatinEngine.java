package com.fatin.app;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * فَطِن detector for background use (Android notification listener).
 * Java port of rules/engine.py + model/features.py + model/scoring.py, driven by the
 * same rules JSON and exported model JSON. tests/test_java_parity.py checks it
 * against the Python reference.
 */
@SuppressWarnings("unchecked")
public final class FatinEngine {

    // ------------------------------------------------------------ result types
    public static final class Hit {
        public final String ruleId, category, severity, reason, reasonAr;
        public final double weight;
        public final List<int[]> spans = new ArrayList<>();
        public final List<String> matches = new ArrayList<>();

        Hit(String id, Map<String, Object> meta) {
            ruleId = id;
            category = (String) meta.get("category");
            weight = ((Number) meta.get("weight")).doubleValue();
            severity = (String) meta.get("severity");
            reason = (String) meta.get("reason");
            Object ra = meta.get("reason_ar");
            reasonAr = ra == null ? "" : (String) ra;
        }
    }

    public static final class Result {
        public int score;
        public String verdict;
        public double ruleScore, prob;
        public List<Hit> hits;
        /** "tx" when the on-device context model scored it, "tfidf" for the word model fallback. */
        public String model = "tfidf";
    }

    /** Anything that turns a message into a scam probability (the context model). */
    public interface ProbSource { double prob(String text) throws Exception; }

    private volatile ProbSource context;
    private volatile Map<String, Object> contextParams;

    /** Use the context model (with its own blend parameters) instead of the word model. */
    public void setContextModel(ProbSource src, String paramsJson) {
        contextParams = (Map<String, Object>) MiniJson.parse(paramsJson);
        context = src;
    }

    public boolean hasContextModel() { return context != null; }

    // ------------------------------------------------------------ normalization
    private static final Map<Character, String> LETTER_MAP = new HashMap<>();
    private static final Set<Character> DROP = new HashSet<>();
    static final Set<Character> HOMOGLYPHS = new HashSet<>();

    static {
        String[][] m = {{"أ", "ا"}, {"إ", "ا"}, {"آ", "ا"}, {"ٱ", "ا"}, {"ى", "ي"}, {"ئ", "ي"}, {"ؤ", "و"}, {"ة", "ه"},
                {"’", "'"}, {"‘", "'"}, {"ʼ", "'"}};
        for (String[] p : m) LETTER_MAP.put(p[0].charAt(0), p[1]);
        String ar = "٠١٢٣٤٥٦٧٨٩", fa = "۰۱۲۳۴۵۶۷۸۹";
        for (int d = 0; d < 10; d++) {
            LETTER_MAP.put(ar.charAt(d), String.valueOf(d));
            LETTER_MAP.put(fa.charAt(d), String.valueOf(d));
        }
        for (char c = 0x064B; c < 0x0653; c++) DROP.add(c);
        for (char c : new char[]{'ٰ', 'ـ', '‌', '‍', '‎', '‏', '؜', '﻿'}) DROP.add(c);
        for (char c : new char[]{'\u200b', '\u2060', '\u00ad'}) DROP.add(c); // zero-width space, word joiner, soft hyphen
        // direction marks and isolates, invisible operators, Mongolian vowel separator, variation selectors
        for (int[] r : new int[][]{{0x202A, 0x202F}, {0x2061, 0x206A}, {0x180E, 0x180F}, {0xFE00, 0xFE10}})
            for (int c = r[0]; c < r[1]; c++) DROP.add((char) c);
        // Persian/Urdu look-alike letters scammers swap in to dodge word filters
        String[][] fa2 = {{"ی", "ي"}, {"ې", "ي"}, {"ے", "ي"}, {"ک", "ك"}, {"ڪ", "ك"}, {"ھ", "ه"}, {"ہ", "ه"}, {"ۀ", "ه"}, {"ۃ", "ه"}};
        for (String[] p : fa2) LETTER_MAP.put(p[0].charAt(0), p[1]);
        // Cyrillic and Greek letters that look Latin: read as Latin, but a link written with them is never official.
        String hg = "аaеeоoрpсcхxуyіiјjѕsԁdԛqԝwһhӏlкkмmтtвbнhαaοoεeιiκkνvρpτtυuχx";
        for (int k = 0; k < hg.length(); k += 2) { HOMOGLYPHS.add(hg.charAt(k)); LETTER_MAP.put(hg.charAt(k), String.valueOf(hg.charAt(k + 1))); }
    }

    // Undo tricks that split words and links on purpose (mirrors _DEFANG/_SPACED in rules/engine.py).
    private static final Pattern[] DEFANG = {
            Pattern.compile("hxxp"),
            Pattern.compile("(?<=[a-z0-9][.-])\n(?=[a-z0-9])"),
            Pattern.compile("\\[:\\]"),
            Pattern.compile(" ?[\\[({] ?(?:\\.|dot|نقطه) ?[\\])}] ?"),
            Pattern.compile("(?<=[a-z0-9]) +(?:dot|نقطه) +(?=(?:com|net|org|sa|info|ly|me|co|io|xyz|top|site|online|link|shop|app|cc)(?![a-z0-9]))"),
    };
    private static final String[] DEFANG_TO = {"http", "", ":", ".", "."};
    private static final Pattern[] SPACED = {
            Pattern.compile("(?<![\u0621-\u064a])[\u0621-\u064a](?: [\u0621-\u064a]){2,}(?![\u0621-\u064a])"),
            Pattern.compile("(?<![a-z0-9])[a-z](?: [a-z]){3,}(?![a-z0-9])"),
    };

    private static Norm rejoinPass(Norm n, Pattern rx, String to) {
        StringBuilder out = new StringBuilder();
        List<Integer> st = new ArrayList<>(), en = new ArrayList<>();
        Matcher m = rx.matcher(n.text);
        int last = 0;
        while (m.find()) {
            if (m.end() <= m.start()) continue;
            for (int k = last; k < m.start(); k++) { out.append(n.text.charAt(k)); st.add(n.start[k]); en.add(n.end[k]); }
            if (to != null) {
                for (int k = 0; k < to.length(); k++) { out.append(to.charAt(k)); st.add(n.start[m.start()]); en.add(n.end[m.start()]); }
            } else {
                for (int k = m.start(); k < m.end(); k++)
                    if (n.text.charAt(k) != ' ') { out.append(n.text.charAt(k)); st.add(n.start[k]); en.add(n.end[k]); }
            }
            last = m.end();
        }
        for (int k = last; k < n.text.length(); k++) { out.append(n.text.charAt(k)); st.add(n.start[k]); en.add(n.end[k]); }
        int[] a = new int[st.size()], b = new int[en.size()];
        for (int k = 0; k < a.length; k++) { a[k] = st.get(k); b[k] = en.get(k); }
        return new Norm(out.toString(), a, b);
    }

    private static Norm rejoin(Norm n) {
        for (int i = 0; i < DEFANG.length; i++) n = rejoinPass(n, DEFANG[i], DEFANG_TO[i]);
        for (Pattern p : SPACED) n = rejoinPass(n, p, null);
        return n;
    }

    /** Normalized text plus, for every normalized char, the [start,end) of the original code point. */
    static final class Norm {
        final String text;
        final int[] start, end;
        Norm(String t, int[] s, int[] e) { text = t; start = s; end = e; }
    }

    static Norm normalizeWithMap(String text) {
        StringBuilder out = new StringBuilder();
        List<Integer> st = new ArrayList<>(), en = new ArrayList<>();
        int i = 0;
        while (i < text.length()) {
            int cp = text.codePointAt(i);
            int len = Character.charCount(cp);
            int s = i, e = i + len;
            i = e;
            String ch = new String(Character.toChars(cp));
            if (len == 1 && DROP.contains(ch.charAt(0))) continue;
            String piece = Normalizer.normalize(ch, Normalizer.Form.NFKC);
            int j = 0;
            while (j < piece.length()) {
                int cp2 = piece.codePointAt(j);
                String c0 = new String(Character.toChars(cp2));
                j += Character.charCount(cp2);
                if (c0.length() == 1 && DROP.contains(c0.charAt(0))) continue;
                String mapped = c0.length() == 1 && LETTER_MAP.containsKey(c0.charAt(0)) ? LETTER_MAP.get(c0.charAt(0)) : c0;
                String c = mapped.toLowerCase(Locale.ROOT);
                for (int k = 0; k < c.length(); k++) {
                    out.append(c.charAt(k));
                    st.add(s);
                    en.add(e);
                }
            }
        }
        int[] a = new int[st.size()], b = new int[en.size()];
        for (int k = 0; k < a.length; k++) { a[k] = st.get(k); b[k] = en.get(k); }
        return rejoin(new Norm(out.toString(), a, b));
    }

    public static String normalize(String text) { return normalizeWithMap(text).text; }

    static String normalizePattern(String p) {
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < p.length(); i++) {
            char c = p.charAt(i);
            if (DROP.contains(c)) continue;
            b.append(LETTER_MAP.containsKey(c) ? LETTER_MAP.get(c) : String.valueOf(c));
        }
        return b.toString();
    }

    private static final String ASCII_B = "(?:(?<![a-z0-9_])(?=[a-z0-9_])|(?<=[a-z0-9_])(?![a-z0-9_]))";
    private static final String AR_START = "(?<![\\u0600-\\u06FFa-z0-9])(?:وال|بال|فال|لل|ال|و|ب|ل|ف)?";
    private static final String AR_END = "(?![\\u0600-\\u06FF])";

    static Pattern compilePattern(String p) {
        p = normalizePattern(p).replace("\\b", ASCII_B).replace("⟨", AR_START).replace("⟩", AR_END);
        return Pattern.compile(p);
    }

    private static final String TLD_HINT = "(?:com|net|org|sa|info|me|cc|xyz|top|co|io|ly|gd|at|gl|ee|id|to|ws|pw|tk|ml|ga|cf|gq|link|site|online|shop|live|click|icu|buzz|vip|work|support|cfd|sbs|rest|fun|app|store|life|lol|best|today|services|help|center|ae|kw|qa|bh|om|eg|jo|uk|us|biz|cyou|monster|quest|tech|xn--[a-z0-9-]+)";
    private static final Pattern URL_RE = Pattern.compile(
            "(?:https?://|www\\.)[^\\s<>\"'،]+"
                    + "|(?<![a-z0-9@._-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)+" + TLD_HINT + "(?![a-z0-9-])(?:[/?#][^\\s<>\"'،]*)?");
    /** The text with every web address taken out (used to spot a message that is only a link). */
    static String withoutLinks(String text) {
        return URL_RE.matcher(text.toLowerCase(java.util.Locale.ROOT)).replaceAll(" ");
    }

    static boolean hasLink(String text) {
        return URL_RE.matcher(text.toLowerCase(java.util.Locale.ROOT)).find();
    }

    /** The host of every web address in the text, e.g. "my.stc" or "bit.ly". */
    static List<String> linkHosts(String text) {
        List<String> hosts = new ArrayList<>();
        Matcher m = URL_RE.matcher(normalize(text));
        while (m.find()) {
            String raw = m.group();
            while (!raw.isEmpty() && TRAIL.indexOf(raw.charAt(raw.length() - 1)) >= 0) raw = raw.substring(0, raw.length() - 1);
            if (!raw.contains(".")) continue;
            String host = raw.replaceFirst("^https?://", "").split("[/?#]", 2)[0];
            String[] at = host.split("@", -1);
            host = at[at.length - 1].split(":", -1)[0].replaceAll("^\\.+|\\.+$", "");
            if (host.startsWith("www.")) host = host.substring(4);
            if (!host.isEmpty()) hosts.add(host);
        }
        return hosts;
    }

    private static final String TRAIL = ".,;:!?)]}>،؟»\"'*";

    // ------------------------------------------------------------ rules data
    private final Map<String, Object> categories;
    private final List<Map<String, Object>> rules = new ArrayList<>();
    private final List<List<Pattern>> compiled = new ArrayList<>();
    private final Map<String, Object> urlRules;
    private final List<Map<String, Object>> comboRules;
    private final List<Map<String, Object>> senderRules;
    private final Set<String> shorteners, suspiciousTlds, multiSuffixes, officialDomains, officialLabels = new HashSet<>();
    private final List<String> officialSuffixes;
    private final Map<String, Object> brands;
    private final Set<String> knownSites, freeHosting, baitWords, brandAffixes;
    private final List<String> longKws = new ArrayList<>();
    private final List<String> brandSafe;

    // ------------------------------------------------------------ model data
    private final Map<String, double[]> features = new HashMap<>();
    private final int[] charN;
    private final double intercept;
    private final boolean sublinear;
    private final Map<String, Object> params;

    public FatinEngine(String rulesJson, String modelJson) {
        Map<String, Object> d = (Map<String, Object>) MiniJson.parse(rulesJson);
        categories = (Map<String, Object>) d.get("categories");
        for (Object o : (List<Object>) d.get("rules")) {
            Map<String, Object> r = (Map<String, Object>) o;
            rules.add(r);
            List<Pattern> ps = new ArrayList<>();
            for (Object p : (List<Object>) r.get("patterns")) ps.add(compilePattern((String) p));
            compiled.add(ps);
        }
        urlRules = (Map<String, Object>) d.get("url_rules");
        senderRules = new ArrayList<>();
        if (d.get("sender_rules") != null) for (Object o : (List<Object>) d.get("sender_rules")) senderRules.add((Map<String, Object>) o);
        comboRules = new ArrayList<>();
        for (Object o : (List<Object>) d.get("combo_rules")) comboRules.add((Map<String, Object>) o);
        Map<String, Object> ud = (Map<String, Object>) d.get("url_data");
        shorteners = strSet(ud.get("shorteners"));
        suspiciousTlds = strSet(ud.get("suspicious_tlds"));
        multiSuffixes = strSet(ud.get("multi_part_suffixes"));
        officialDomains = strSet(ud.get("official_domains"));
        officialSuffixes = new ArrayList<>(strList(ud.get("official_suffixes")));
        brands = (Map<String, Object>) ud.get("brands");
        for (String dom : officialDomains) officialLabels.add(dom.split("\\.")[0]);
        knownSites = strSet(ud.get("known_sites"));
        freeHosting = strSet(ud.get("free_hosting"));
        baitWords = strSet(ud.get("bait_words"));
        brandAffixes = strSet(ud.get("brand_affixes"));
        brandSafe = new ArrayList<>(strList(ud.get("brand_safe_words")));
        brandSafe.sort((x, y) -> y.length() - x.length());
        for (Object kws : brands.values()) for (String kw : strList(kws)) if (kw.length() >= 5) longKws.add(kw);

        Map<String, Object> m = (Map<String, Object>) MiniJson.parse(modelJson);
        if (!"fatin-tfidf-lr-v1".equals(m.get("format"))) throw new IllegalArgumentException("Unknown model format");
        for (Map.Entry<String, Object> e : ((Map<String, Object>) m.get("features")).entrySet()) {
            List<Object> v = (List<Object>) e.getValue();
            features.put(e.getKey(), new double[]{((Number) v.get(0)).doubleValue(), ((Number) v.get(1)).doubleValue()});
        }
        List<Object> cn = (List<Object>) m.get("char_n");
        charN = new int[cn.size()];
        for (int k = 0; k < charN.length; k++) charN[k] = ((Number) cn.get(k)).intValue();
        intercept = ((Number) m.get("intercept")).doubleValue();
        sublinear = Boolean.TRUE.equals(m.get("sublinear_tf"));
        params = (Map<String, Object>) m.get("params");
    }

    private static List<String> strList(Object o) {
        List<String> out = new ArrayList<>();
        for (Object x : (List<Object>) o) out.add((String) x);
        return out;
    }

    private static Set<String> strSet(Object o) { return new HashSet<>(strList(o)); }

    public Map<String, Object> category(String id) { return (Map<String, Object>) categories.get(id); }

    // ------------------------------------------------------------ URLs
    String registeredDomain(String host) {
        String[] parts = host.split("\\.", -1);
        int n = parts.length;
        if (n >= 3 && multiSuffixes.contains(parts[n - 2] + "." + parts[n - 1])) return parts[n - 3] + "." + parts[n - 2] + "." + parts[n - 1];
        if (n >= 2) return parts[n - 2] + "." + parts[n - 1];
        return host;
    }

    private static boolean nonAscii(String s) {
        for (int i = 0; i < s.length(); i++) if (s.charAt(i) > 127) return true;
        return false;
    }

    boolean isOfficial(String host) {
        // Letters from other alphabets (e.g. Cyrillic "у" for "y") are never an official address.
        if (nonAscii(host)) return false;
        String reg = registeredDomain(host);
        if (officialDomains.contains(reg) || officialDomains.contains(host)) return true;
        for (String s : officialSuffixes) if (host.equals(s) || host.endsWith("." + s)) return true;
        return false;
    }

    /** Big sites friends share every day: a link there gets no "check this link" notice
     *  (the message itself is still checked and alerts as usual if it looks like a scam). */
    private static final Pattern SHOP_NAME = Pattern.compile("(?<![A-Za-z0-9./@-])(?:[A-Z0-9-]+\\.)+[A-Z]{2,}(?![A-Za-z0-9./-])");
    private static final String[] EVERYDAY_SITES = {"youtube.com", "youtu.be", "tiktok.com", "instagram.com",
            "x.com", "twitter.com", "snapchat.com", "linkedin.com", "wikipedia.org", "google.com", "xebo.ai"};

    /** True if the message has a link that is not to an official or everyday site. Nothing offline
     *  proves an unknown link is safe, so it is worth a look in فَطِن before opening. */
    public boolean hasUncheckedLink(String text) {
        // Bank SMS name the shop in capitals ("GAMESTORE.COM"): a label, not a link to tap.
        Set<String> shopNames = new HashSet<>();
        Matcher caps = SHOP_NAME.matcher(text);
        while (caps.find()) shopNames.add(caps.group().toLowerCase(java.util.Locale.ROOT));
        for (String host : linkHosts(text)) {
            if (isOfficial(host) || shopNames.contains(host)) continue;
            boolean everyday = false;
            for (String d : EVERYDAY_SITES) if (host.equals(d) || host.endsWith("." + d)) everyday = true;
            if (!everyday) return true;
        }
        return false;
    }

    static int levenshtein(String a, String b) {
        if (a.equals(b)) return 0;
        int[] prev = new int[b.length() + 1];
        for (int j = 0; j <= b.length(); j++) prev[j] = j;
        for (int i = 1; i <= a.length(); i++) {
            int[] cur = new int[b.length() + 1];
            cur[0] = i;
            for (int j = 1; j <= b.length(); j++)
                cur[j] = Math.min(Math.min(prev[j] + 1, cur[j - 1] + 1), prev[j - 1] + (a.charAt(i - 1) != b.charAt(j - 1) ? 1 : 0));
            prev = cur;
        }
        return prev[b.length()];
    }

    private static boolean endsWithAny(String host, Set<String> domains) {
        for (String d : domains) if (host.equals(d) || host.endsWith("." + d)) return true;
        return false;
    }

    /** A short name (stc, spl, sab...) counts only alone or glued to digits or a bait affix (stcpay, mystc). */
    private boolean shortKwHit(String t, String kw) {
        if (t.equals(kw)) return true;
        String rest;
        if (t.startsWith(kw)) rest = t.substring(kw.length());
        else if (t.endsWith(kw)) rest = t.substring(0, t.length() - kw.length());
        else return false;
        return rest.matches("\\d+") || brandAffixes.contains(rest);
    }

    String brandHit(String host, String reg) {
        for (String w : brandSafe) { host = host.replace(w, "-"); reg = reg.replace(w, "-"); }
        String[] tokens = host.split("[.\\-_]", -1);
        for (Map.Entry<String, Object> e : brands.entrySet()) {
            for (String kw : strList(e.getValue())) {
                if (kw.length() <= 4) {
                    for (String t : tokens) if (shortKwHit(t, kw)) return e.getKey();
                } else if (host.contains(kw)) return e.getKey();
            }
        }
        String label = reg.split("\\.")[0];
        if (label.length() >= 5) {
            for (String off : officialLabels)
                if (off.length() >= 5 && !label.equals(off) && levenshtein(label, off) <= 2) return off;
        }
        for (String t : tokens) {
            if (t.length() < 5) continue;
            for (String kw : longKws)
                if (Math.abs(t.length() - kw.length()) <= 1 && levenshtein(t, kw) == 1) return kw;
        }
        return null;
    }

    /** Throwaway-looking name: many digits (dash72635) or letters and digits mixed (qw7k2x). */
    static boolean randomLabel(String label) {
        int digits = 0, switches = 0, prev = -1;
        for (char c : label.toCharArray()) {
            boolean dig = c >= '0' && c <= '9';
            boolean let = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
            if (!(dig || let)) continue;
            if (dig) digits++;
            int k = dig ? 1 : 0;
            if (prev >= 0 && prev != k) switches++;
            prev = k;
        }
        return digits >= 4 || (digits >= 2 && switches >= 3);
    }

    List<String> analyzeUrl(String raw) {
        List<String> flags = new ArrayList<>();
        flags.add("url_present");
        if (raw.startsWith("http://")) flags.add("url_no_https");
        String s = raw.replaceFirst("^https?://", "");
        int cut = s.length();
        for (int i = 0; i < s.length(); i++) { char c = s.charAt(i); if (c == '/' || c == '?' || c == '#') { cut = i; break; } }
        String authority = s.substring(0, cut), path = s.substring(cut).toLowerCase(Locale.ROOT);
        // https://absher.sa@evil.com: the browser goes to evil.com, the part before @ is only decoration
        String[] at = authority.split("@", -1);
        boolean atTrick = at.length > 1 && at[0].contains(".");
        String host = at[at.length - 1].split(":", -1)[0];
        host = host.replaceAll("^\\.+|\\.+$", "");
        if (host.startsWith("www.")) host = host.substring(4);
        String reg = registeredDomain(host);
        if (host.matches("\\d{1,3}(\\.\\d{1,3}){3}")) {
            boolean ok = true;
            for (String o : host.split("\\.")) if (Integer.parseInt(o) > 255) ok = false;
            if (ok) { flags.add("url_ip_host"); if (atTrick) flags.add("url_at_trick"); return flags; }
        }
        if (isOfficial(host)) { flags.add("url_official"); return flags; }
        boolean ascii = !nonAscii(host);
        if (!atTrick && ascii && endsWithAny(host, knownSites)) { flags.add("url_known_site"); return flags; }
        if (atTrick) flags.add("url_at_trick");
        if (shorteners.contains(host) || shorteners.contains(reg)) { flags.add("url_shortener"); return flags; }
        if (host.contains("xn--") || !ascii) flags.add("url_punycode");
        if (brandHit(host, reg) != null) flags.add("url_lookalike");
        boolean free = endsWithAny(host, freeHosting);
        if (free) flags.add("url_free_hosting");
        String siteLabel;
        if (free && !host.equals(reg)) {
            String sub = host.substring(0, host.length() - reg.length() - 1);
            siteLabel = sub.substring(sub.lastIndexOf('.') + 1);
        } else siteLabel = reg.split("\\.")[0];
        if (randomLabel(siteLabel)) flags.add("url_random_domain");
        for (String t : host.split("[.\\-_]", -1)) if (baitWords.contains(t)) { flags.add("url_bait_words"); break; }
        if (!path.isEmpty()) {
            for (String d : officialDomains) {
                if (Pattern.compile("(?<![a-z0-9-])" + Pattern.quote(d) + "(?![a-z0-9-])").matcher(path).find()) {
                    flags.add("url_brand_in_path");
                    break;
                }
            }
        }
        String tld = host.substring(host.lastIndexOf('.') + 1);
        if (suspiciousTlds.contains(tld)) flags.add("url_suspicious_tld");
        int dots = 0, hy = 0;
        for (char c : host.toCharArray()) { if (c == '.') dots++; if (c == '-') hy++; }
        if (dots >= 3 || hy >= 2) flags.add("url_many_subdomains");
        return flags;
    }

    // ------------------------------------------------------------ rules
    public List<Hit> analyzeRules(String text) { return analyzeRules(text, null, null); }

    private static final Pattern PHONE_STRIP = Pattern.compile("[\\s\\-().\u200e\u200f\u202a-\u202e\u2066-\u2069]");
    private static final Pattern PHONE = Pattern.compile("\\+?[0-9]{7,15}");

    /** A plain number (not a registered sender name like STC or AlRajhiBank, and not a saved contact's name). */
    public static boolean isPhoneNumber(String sender) {
        if (sender == null) return false;
        String s = PHONE_STRIP.matcher(sender).replaceAll("");
        StringBuilder b = new StringBuilder();
        for (char c : s.toCharArray()) {
            if (c >= '\u0660' && c <= '\u0669') b.append((char) ('0' + c - '\u0660'));
            else if (c >= '\u06F0' && c <= '\u06F9') b.append((char) ('0' + c - '\u06F0'));
            else b.append(c);
        }
        return PHONE.matcher(b).matches();
    }

    /** channel ("sms", "whatsapp", ...) and sender come from the background check; sender rules only ADD risk. */
    public List<Hit> analyzeRules(String text, String channel, String sender) {
        text = cap(text);
        Norm n = normalizeWithMap(text);
        LinkedHashMap<String, Hit> hits = new LinkedHashMap<>();
        for (int r = 0; r < rules.size(); r++) {
            Map<String, Object> rule = rules.get(r);
            for (Pattern p : compiled.get(r)) {
                Matcher m = p.matcher(n.text);
                while (m.find()) {
                    if (m.end() <= m.start()) continue;
                    add(hits, (String) rule.get("id"), rule, new int[]{n.start[m.start()], n.end[m.end() - 1]}, text);
                }
            }
        }
        Matcher m = URL_RE.matcher(n.text);
        while (m.find()) {
            String raw = m.group();
            int e = m.end();
            while (!raw.isEmpty() && TRAIL.indexOf(raw.charAt(raw.length() - 1)) >= 0) { raw = raw.substring(0, raw.length() - 1); e--; }
            if (raw.isEmpty() || !raw.contains(".")) continue;
            int[] span = {n.start[m.start()], n.end[e - 1]};
            List<String> flags = analyzeUrl(raw);
            String orig = text.substring(span[0], span[1]).toLowerCase(Locale.ROOT);
            boolean hgUsed = false;
            for (int k = 0; k < orig.length(); k++) if (HOMOGLYPHS.contains(orig.charAt(k))) { hgUsed = true; break; }
            if (hgUsed) {
                flags.remove("url_official");
                if (!flags.contains("url_punycode")) flags.add("url_punycode");
            }
            for (String f : flags) add(hits, f, (Map<String, Object>) urlRules.get(f), span, text);
        }
        Set<String> fired = new HashSet<>(hits.keySet());
        for (Map<String, Object> c : comboRules) {
            boolean ok = true;
            for (Object g : (List<Object>) c.get("all_of")) {
                boolean any = false;
                for (String id : strList(g)) if (fired.contains(id)) { any = true; break; }
                if (!any) { ok = false; break; }
            }
            Object none = c.get("none_of");
            if (ok && none != null) for (String id : strList(none)) if (fired.contains(id)) { ok = false; break; }
            if (ok) add(hits, (String) c.get("id"), c, null, text);
        }
        if (channel != null && sender != null && senderRules != null) {
            Set<String> fired2 = new HashSet<>(hits.keySet());
            String kind = isPhoneNumber(sender) ? "phone_number" : "name";
            for (Map<String, Object> s : senderRules) {
                if (!strList(s.get("channels")).contains(channel) || !kind.equals(s.get("sender"))) continue;
                for (String id : strList(s.get("any_of"))) if (fired2.contains(id)) { add(hits, (String) s.get("id"), s, null, text); break; }
            }
        }
        List<Hit> out = new ArrayList<>(hits.values());
        out.sort((a, b) -> Double.compare(b.weight, a.weight));
        return out;
    }

    private static void add(Map<String, Hit> hits, String id, Map<String, Object> meta, int[] span, String text) {
        Hit h = hits.get(id);
        if (h == null) { h = new Hit(id, meta); hits.put(id, h); }
        if (span != null) {
            for (int[] s : h.spans) if (s[0] == span[0] && s[1] == span[1]) return;
            h.spans.add(span);
            h.matches.add(text.substring(span[0], span[1]));
        }
    }

    public static double ruleScore(List<Hit> hits) {
        double keep = 1, neg = 0;
        for (Hit h : hits) {
            if (h.weight > 0) keep *= 1 - Math.min(h.weight, 95) / 100.0;
            else neg += -h.weight;
        }
        return Math.max(0, Math.min(100, (1 - keep) * 100 - neg));
    }

    // ------------------------------------------------------------ classifier
    private static final Pattern C_URL = Pattern.compile("(?:https?://|www\\.)[^\\s]+|(?<![a-z0-9@._-])(?:[a-z0-9-]+\\.)+[a-z]{2,}(?:/[^\\s]*)?");
    private static final Pattern C_PHONE = Pattern.compile("(?:\\+?966|00966|0)5[0-9]{8}|(?:\\+|00)[0-9]{9,14}|[0-9]{9,}");
    private static final Pattern C_NUM = Pattern.compile("[0-9]+");
    private static final Pattern C_TOKEN = Pattern.compile("[a-z0-9_\\u0600-\\u06FF]+");

    static String clean(String text) {
        String t = normalize(text);
        t = C_URL.matcher(t).replaceAll(" urltok ");
        t = C_PHONE.matcher(t).replaceAll(" phonetok ");
        return C_NUM.matcher(t).replaceAll("0");
    }

    List<String> featuresOf(String text) {
        String t = clean(text);
        List<String> words = new ArrayList<>();
        Matcher m = C_TOKEN.matcher(t);
        while (m.find()) words.add(m.group());
        List<String> f = new ArrayList<>();
        for (String w : words) f.add("w:" + w);
        for (int i = 0; i + 1 < words.size(); i++) f.add("b:" + words.get(i) + " " + words.get(i + 1));
        for (String w : words) {
            String p = " " + w + " ";
            for (int n : charN) for (int i = 0; i + n <= p.length(); i++) f.add("c:" + p.substring(i, i + n));
        }
        return f;
    }

    public double predictProb(String text) {
        Map<String, Integer> counts = new HashMap<>();
        for (String f : featuresOf(text)) if (features.containsKey(f)) counts.merge(f, 1, Integer::sum);
        double norm = 0;
        List<double[]> vals = new ArrayList<>();
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            double[] ic = features.get(e.getKey());
            double v = (sublinear ? 1 + Math.log(e.getValue()) : e.getValue()) * ic[0];
            vals.add(new double[]{v, ic[1]});
            norm += v * v;
        }
        norm = Math.sqrt(norm);
        if (norm == 0) norm = 1;
        double z = intercept;
        for (double[] vc : vals) z += vc[0] / norm * vc[1];
        return 1 / (1 + Math.exp(-z));
    }

    static final int WIN_MAX_WORDS = 80, WIN_SIZE = 60, WIN_STEP = 30;
    private static final Pattern WS = Pattern.compile("[ \\t\\n\\r]+");

    static List<String> windows(String text) {
        List<String> words = new ArrayList<>();
        for (String w : WS.split(text)) if (!w.isEmpty()) words.add(w);
        List<String> out = new ArrayList<>();
        out.add(text);
        if (words.size() <= WIN_MAX_WORDS) return out;
        for (int i = 0; ; i += WIN_STEP) {
            out.add(String.join(" ", words.subList(i, Math.min(words.size(), i + WIN_SIZE))));
            if (i + WIN_SIZE >= words.size()) return out;
        }
    }

    // ------------------------------------------------------------ final verdict
    private static final Set<String> RISKY_LINK = new HashSet<>(Arrays.asList("url_shortener", "url_ip_host", "url_punycode", "url_lookalike", "url_suspicious_tld", "url_many_subdomains",
            "url_at_trick", "url_brand_in_path", "url_free_hosting", "url_random_domain", "url_bait_words"));

    private static double p(Map<String, Object> prm, String k) { return ((Number) prm.get(k)).doubleValue(); }

    public Result analyze(String text) { return analyze(text, null, null); }

    /** Characters analyzed per message (same limit in rules/engine.py and app.js): keeps every regex fast on huge crafted input. */
    public static final int MAX_TEXT = 5000;

    static String cap(String text) { return text != null && text.length() > MAX_TEXT ? text.substring(0, MAX_TEXT) : text; }

    public Result analyze(String text, String channel, String sender) {
        text = cap(text);
        Result r = new Result();
        r.hits = analyzeRules(text, channel, sender);
        Map<String, Object> prm = params;
        ProbSource ctx = context;
        r.prob = -1;
        // Long messages are also read in word windows; the highest probability counts (mirrors model/scoring.py windows()).
        double best = -1, bestWord = -1;
        boolean ctxOk = ctx != null;
        for (String w : windows(text)) {
            double word = predictProb(w);
            bestWord = Math.max(bestWord, word);
            if (ctxOk) {
                try {
                    // Shipped setting: average the context model with the word model (best on the unseen test set)
                    double mw = contextParams.containsKey("mix_word") ? p(contextParams, "mix_word") : 0.5;
                    best = Math.max(best, mw * word + (1 - mw) * ctx.prob(w));
                } catch (Exception e) { ctxOk = false; }
            }
        }
        if (ctxOk) { r.prob = best; prm = contextParams; r.model = "tx"; } else r.prob = bestWord;
        r.ruleScore = ruleScore(r.hits);
        return combine(r, prm);
    }

    /** Same blend as model/scoring.py combine(). */
    static Result combine(Result r, Map<String, Object> prm) {
        double w = p(prm, "w_classifier");
        double score = w * r.prob * 100 + (1 - w) * r.ruleScore;
        boolean veto = prm.containsKey("veto_below") && r.prob < p(prm, "veto_below");
        List<Object> vetoable = prm.containsKey("vetoable") ? (List<Object>) prm.get("vetoable") : Collections.emptyList();
        boolean critical = false, risky = false, official = false;
        for (Hit h : r.hits) {
            if ("critical".equals(h.severity) && !(veto && vetoable.contains(h.ruleId))) critical = true;
            if (RISKY_LINK.contains(h.ruleId)) risky = true;
            if ("url_official".equals(h.ruleId) || "combo_code_notice".equals(h.ruleId)) official = true;
        }
        if (critical) score = Math.max(score, p(prm, "critical_floor"));
        else if (official && !risky) score = Math.min(score, p(prm, "official_cap"));
        score = Math.max(0, Math.min(100, score));
        r.score = (int) Math.rint(score); // banker's rounding, like Python round()
        r.verdict = r.score >= p(prm, "scam_at") ? "scam" : r.score >= p(prm, "suspicious_at") ? "suspicious" : "safe";
        return r;
    }

    /** Short Arabic reason for the alert notification (strongest category title). */
    public String topReasonAr(Result r) {
        for (Hit h : r.hits) {
            if (h.weight <= 0 || "combo".equals(h.category)) continue;
            Map<String, Object> c = category(h.category);
            if (c != null && c.get("title_ar") != null) return (String) c.get("title_ar");
        }
        return "";
    }
}
