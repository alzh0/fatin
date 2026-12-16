/* فَطِن final verdict: combines classifier + rules (mirrors model/scoring.py)
 * and builds the English explanation, highlights and "What to do now" tips. */
(function (root) {
  "use strict";
  const R = root.FatinRules || (typeof require !== "undefined" ? require("./rules.js") : null);
  const RISKY_LINK_RULES = new Set(["url_shortener", "url_ip_host", "url_punycode", "url_lookalike", "url_suspicious_tld", "url_many_subdomains",
    "url_at_trick", "url_brand_in_path", "url_free_hosting", "url_random_domain", "url_bait_words"]);

  function combine(prob, hits, params) {
    const rs = R.ruleScore(hits);
    const w = params.w_classifier;
    let score = w * prob * 100 + (1 - w) * rs;
    const ids = new Set(hits.map((h) => h.rule_id));
    // context model only: it may overrule a word-pattern critical rule it is confident about
    const veto = prob < (params.veto_below || 0);
    const vetoable = new Set(params.vetoable || []);
    const critical = hits.some((h) => h.severity === "critical" && !(veto && vetoable.has(h.rule_id)));
    const riskyLink = [...ids].some((id) => RISKY_LINK_RULES.has(id));
    if (critical) score = Math.max(score, params.critical_floor);
    else if ((ids.has("url_official") || ids.has("combo_code_notice")) && !riskyLink) score = Math.min(score, params.official_cap);
    score = Math.max(0, Math.min(100, score));
    // Python's round() is banker's rounding; match it so both sides agree.
    const r = Math.round(score);
    const rounded = Math.abs(score - Math.trunc(score) - 0.5) < 1e-9 ? (Math.trunc(score) % 2 === 0 ? Math.trunc(score) : Math.trunc(score) + 1) : r;
    const verdict = rounded >= params.scam_at ? "scam" : rounded >= params.suspicious_at ? "suspicious" : "safe";
    return { score: rounded, verdict, rule_score: rs, classifier_prob: prob };
  }

  const VERDICT_TEXT = {
    en: {
      scam: { label: "Scam", summary: "This message shows strong signs of a scam. Do not click, reply, call or share anything." },
      suspicious: { label: "Suspicious", summary: "This message has some warning signs. Verify it through the official app or number before you act." },
      safe: { label: "Looks safe", summary: "No strong warning signs found. Stay careful: never share codes or passwords, even with people you trust." },
    },
    ar: {
      scam: { label: "احتيال", summary: "هذه الرسالة فيها علامات احتيال قوية. لا تضغط على أي رابط، ولا ترد، ولا تتصل، ولا تشارك أي شيء." },
      suspicious: { label: "مشبوهة", summary: "هذه الرسالة فيها بعض علامات الخطر. تحقق منها عبر التطبيق أو الرقم الرسمي قبل أن تتصرف." },
      safe: { label: "تبدو آمنة", summary: "لم نجد علامات خطر قوية. ومع ذلك: لا تشارك الرموز أو كلمات المرور مع أي أحد، حتى لو كان شخصاً تثق فيه." },
    },
  };

  const GENERAL_TIPS = {
    en: {
      scam: ["Do not open the link or call the number in the message.", "Block the sender and delete the message.", "If you already shared a code or card details, call your bank immediately and report it to the competent authorities."],
      suspicious: ["Do not use the link in the message; open the official app or website yourself.", "Call the organization on its official number to confirm."],
      safe: ["Never share one-time codes, passwords or card details with anyone."],
    },
    ar: {
      scam: ["لا تفتح الرابط ولا تتصل بالرقم الموجود في الرسالة.", "احظر المرسل واحذف الرسالة.", "إذا شاركت رمزاً أو بيانات بطاقتك، اتصل ببنكك فوراً وبلّغ الجهات المختصة."],
      suspicious: ["لا تستخدم الرابط الموجود في الرسالة، وافتح التطبيق أو الموقع الرسمي بنفسك.", "اتصل بالجهة على رقمها الرسمي للتأكد."],
      safe: ["لا تشارك رموز التحقق أو كلمات المرور أو بيانات البطاقة مع أي أحد."],
    },
  };

  function localizeCat(cat, lang) {
    if (!cat) return {};
    if (lang !== "ar") return { title: cat.title, explanation: cat.explanation, tip: cat.tip };
    return { title: cat.title_ar || cat.title, explanation: cat.explanation_ar || cat.explanation, tip: cat.tip_ar || cat.tip };
  }

  /** Build the full report shown in the UI. */
  function buildReport(text, ruleResult, clf, params, categories, lang) {
    lang = lang === "en" ? "en" : "ar";
    const reasonOf = (h) => (lang === "ar" && h.reason_ar) || h.reason;
    const hits = ruleResult.hits;
    const res = combine(clf.prob, hits, params);
    // group hits by category -> one warning card per category (most severe first)
    const byCat = new Map();
    for (const h of hits) {
      if (h.weight <= 0 && h.category !== "safe_signal") continue;
      if (!byCat.has(h.category)) byCat.set(h.category, { category: h.category, weight: 0, reasons: [], spans: [] });
      const g = byCat.get(h.category);
      g.weight = Math.max(g.weight, h.weight);
      if (!g.reasons.includes(reasonOf(h))) g.reasons.push(reasonOf(h));
      g.spans.push(...h.spans);
    }
    const warnings = [...byCat.values()]
      .filter((g) => g.category !== "safe_signal")
      .sort((a, b) => b.weight - a.weight)
      .map((g) => Object.assign(g, localizeCat(categories[g.category], lang)));
    const reassurances = byCat.has("safe_signal") ? [Object.assign(byCat.get("safe_signal"), localizeCat(categories.safe_signal, lang))] : [];

    // highlight spans (merge overlaps, keep the strongest category per span)
    const spans = [];
    for (const h of hits) {
      if (h.weight <= 0) continue;
      for (const [s, e] of h.spans) spans.push({ s, e, category: h.category, reason: reasonOf(h), weight: h.weight });
    }
    spans.sort((a, b) => a.s - b.s || b.e - a.e);
    const merged = [];
    for (const sp of spans) {
      const last = merged[merged.length - 1];
      if (last && sp.s < last.e) {
        last.e = Math.max(last.e, sp.e);
        if (!last.reasons.includes(sp.reason)) last.reasons.push(sp.reason);
        if (sp.weight > last.weight) Object.assign(last, { category: sp.category, weight: sp.weight });
      } else merged.push({ s: sp.s, e: sp.e, category: sp.category, weight: sp.weight, reasons: [sp.reason] });
    }

    const tips = [];
    for (const w of warnings.slice(0, 3)) if (w.tip && !tips.includes(w.tip)) tips.push(w.tip);
    for (const t of GENERAL_TIPS[lang][res.verdict]) if (!tips.includes(t)) tips.push(t);

    return Object.assign(res, {
      lang,
      label: VERDICT_TEXT[lang][res.verdict].label,
      summary: VERDICT_TEXT[lang][res.verdict].summary,
      warnings,
      reassurances,
      highlights: merged,
      tips: tips.slice(0, 4),
      urls: ruleResult.urls,
      classifier_top: clf.top,
    });
  }

  // Long messages are also read in overlapping word windows; the highest probability counts (mirrors model/scoring.py).
  const WIN_MAX_WORDS = 80, WIN_SIZE = 60, WIN_STEP = 30;
  function windows(text) {
    const words = text.split(/[ \t\n\r]+/).filter(Boolean);
    if (words.length <= WIN_MAX_WORDS) return [text];
    const out = [text];
    for (let i = 0; ; i += WIN_STEP) {
      out.push(words.slice(i, i + WIN_SIZE).join(" "));
      if (i + WIN_SIZE >= words.length) return out;
    }
  }

  const api = { combine, buildReport, windows, VERDICT_TEXT };
  root.FatinScorer = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : this);
