/* فَطِن phone web app: UI glue. All analysis runs locally in the browser. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const state = { engine: null, clf: null, categories: null };

  const I18N = {
    ar: {
      tagline: "كاشف رسائل الاحتيال", themeTitle: "الوضع الليلي / النهاري",
      heroEyebrow: "يعمل على جهازك فقط", heroTitle: "افحص الرسالة قبل أن تضغط على أي رابط", heroBody: "الصق رسالة SMS أو واتساب أو بريد، ويخبرك «فَطِن» خلال ثوانٍ هل هي آمنة أو مشبوهة أو احتيال.",
      navCheck: "فحص", navProtect: "الحماية", navHistory: "السجل", navAbout: "عن فَطِن", riskLabel: "درجة الخطر", demosSub: "عشرة أمثلة للتجربة، عربي وإنجليزي",
      webBanner: "هذه نسخة ويب مخففة للتجربة. للأداء الكامل، مع نموذج الذكاء الاصطناعي على الجهاز والتنبيهات التلقائية، استخدم تطبيق أندرويد.", webApk: "تحميل التطبيق (APK)", hModel: "معلومات النموذج", tTime: "زمن التحليل", webAbout: "عن فَطِن",
      inputLabel: "نص الرسالة", placeholder: "الصق الرسالة هنا…",
      check: "فحص الرسالة", paste: "الصق وافحص", clear: "مسح", demos: "رسائل تجريبية",
      hMessage: "الرسالة", hint: "اضغط على أي جزء مظلل لتعرف السبب.", hWhy: "لماذا؟", hReassure: "علامات مطمئنة",
      hTips: "ماذا تفعل الآن؟", hTech: "كيف قرر «فَطِن»؟", hHow: "كيف يعمل؟",
      how1: "<b>محرك القواعد والروابط</b> يكتشف طلب رموز التحقق، وطلب البطاقة أو كلمة المرور، والاستعجال، والتهديد، والجوائز، والرسوم المزيفة، واحتيال الوظائف، والروابط المختصرة أو المقلدة.",
      how2: "<b>نموذج الكلمات</b> <bdi dir='ltr' class='nowrap'>(TF-IDF + Logistic Regression)</bdi> مدرّب على رسائل سعودية وخليجية وإنجليزية، يقدّر احتمال أن تكون الرسالة احتيالاً من كلماتها.",
      howAi: "<b>نموذج ذكاء اصطناعي يفهم السياق</b> <bdi dir='ltr' class='nowrap'>(multilingual e5-small)</bdi> يعمل داخل الهاتف، ويفرّق مثلاً بين رسالة رمز حقيقية تقول «لا تشارك الرمز» ورسالة تطلب منك إرسال الرمز.",
      how3: "تُدمج كلها في <b>درجة خطر</b> واحدة مع شرح السبب. كل شيء يعمل داخل التطبيق، حتى في وضع الطيران.",
      footer: "رسالتك لا تغادر جهازك أبداً. «فَطِن» أداة مساعدة وليست ضماناً. إذا شككت، تواصل مع الجهات المختصة.",
      timing: (ms) => `حُلّلت على جهازك خلال ${ms} ملي ثانية`,
      noWarnTitle: "لم نجد علامات خطر", noWarnBody: "محرك القواعد لم يجد أنماط احتيال معروفة في هذه الرسالة.",
      tClf: "احتمال الاحتيال حسب المصنّف", tRules: "درجة محرك القواعد", tFinal: "الدرجة النهائية",
      tFinalHow: (w) => `${w}% مصنّف + ${100 - w}% قواعد (+ حدود أمان)`, tCues: "أقوى مؤشرات المصنّف", tModel: "النموذج", mTx: "نموذج ذكاء اصطناعي يفهم السياق (على الجهاز)", mTfidf: "نموذج الكلمات", tLink: "الرابط", tChecks: "الفحوصات", tNoLinks: "لا توجد روابط",
      loadErr: "تعذر تحميل الكاشف: ",
      pTitle: "الحماية التلقائية", pOn: "«فَطِن» يفحص الرسائل الواردة وينبهك فور وصول رسالة مشبوهة", pOff: "فعّلها ليفحص «فَطِن» رسائلك الواردة تلقائياً", pChipOn: "مفعّلة", pChipOff: "غير مفعّلة",
      pBody: "يقرأ رسائل SMS وواتساب والبريد على جهازك فقط، ولا يحفظ أو يرسل أي رسالة.",
      pEnable: "تفعيل الحماية", kaTitle: "لتصلك التنبيهات دائماً", kaBody: "بعض الجوالات توقف التطبيقات في الخلفية وهي غير موصولة بالشاحن. خطوة أو خطوتان وتنتهي.", ka1: "اسمح لفَطِن بالعمل في الخلفية", ka2: "تأكد أن فَطِن ليس في «التطبيقات النائمة»", ka2Hint: "إذا ظهر فَطِن في القائمة، أزِله منها.", ka2Done: "تم الفحص ✓", kaAllow: "سماح", kaOpen: "فتح", kaDone: "تم ✓", kaTodo: "مطلوب", pManage: "إعدادات الحماية", pTest: "جرّب تنبيهاً تجريبياً", pTestSent: "سيصلك تنبيه تجريبي خلال 3 ثوانٍ…",
      simSms: "SMS", simWa: "واتساب", simMail: "بريد",
      clipTitle: "نسخت رابطاً. هل تريد فحصه؟", clipBtn: "افحصه",
      sTitle: "حمايتك", sChecked: "فُحصت", sScam: "احتيال", sSus: "مشبوهة", sLatest: "آخر التنبيهات",
      sNone: "لا توجد تنبيهات بعد.", sPrivate: "هذه الأرقام محفوظة على جهازك فقط.", sReset: "تصفير",
      vScam: "احتيال", vSuspicious: "مشبوهة", sAuto: "تلقائي", sManual: "يدوي",
    },
    en: {
      tagline: "Scam message checker", themeTitle: "Dark / light mode",
      heroEyebrow: "Runs on your device only", heroTitle: "Check a message before you tap any link", heroBody: "Paste an SMS, WhatsApp or email message and «فَطِن» tells you in seconds if it is safe, suspicious or a scam.",
      navCheck: "Check", navProtect: "Protection", navHistory: "History", navAbout: "About", riskLabel: "Risk score", demosSub: "Ten examples to try, Arabic and English",
      webBanner: "This is a lighter web demo. For the full performance, with the on-device AI model and automatic alerts, use the Android app.", webApk: "Download the app (APK)", hModel: "Model details", tTime: "Analysis time", webAbout: "About فَطِن",
      inputLabel: "Message text", placeholder: "Paste the message here…",
      check: "Check message", paste: "Paste & check", clear: "Clear", demos: "Demo messages",
      hMessage: "Message", hint: "Tap a highlighted part to see why.", hWhy: "Why", hReassure: "Reassuring signs",
      hTips: "What to do now", hTech: "How «فَطِن» decided", hHow: "How it works",
      how1: "<b>Rules &amp; link engine</b> spots OTP requests, card/password requests, urgency, threats, prizes, fake fees, job scams and look-alike or shortened links.",
      how2: "<b>Word model</b> (TF-IDF + Logistic Regression, trained on Saudi/Gulf Arabic and English messages) estimates the scam probability from the words.",
      howAi: "<b>Context-aware AI model</b> (multilingual e5-small) runs on the phone and tells, for example, a real code SMS that says “never share this code” from a message asking you to send the code.",
      how3: "All of them are combined into one <b>risk score</b> with the reasons shown. Everything runs inside this app, even in airplane mode.",
      footer: "Your message never leaves this device. «فَطِن» is a decision aid, not a guarantee. When in doubt, contact the competent authorities.",
      timing: (ms) => `Analyzed on this device in ${ms} ms`,
      noWarnTitle: "No warning signs found", noWarnBody: "The rules engine did not find known scam patterns in this message.",
      tClf: "AI classifier scam probability", tRules: "Rules engine score", tFinal: "Final score",
      tFinalHow: (w) => `${w}% classifier + ${100 - w}% rules (+ safety floors)`, tCues: "Strongest AI cues", tModel: "Model", mTx: "On-device context AI model", mTfidf: "Word model", tLink: "Link", tChecks: "Checks", tNoLinks: "No links found",
      loadErr: "Could not load the detector: ",
      pTitle: "Automatic protection", pOn: "«فَطِن» checks incoming messages and alerts you when one looks risky", pOff: "Turn it on so «فَطِن» checks incoming messages for you", pChipOn: "On", pChipOff: "Off",
      pBody: "Checks message notifications (SMS, WhatsApp, email) on this phone only. No message is stored or sent anywhere.",
      pEnable: "Turn on protection", kaTitle: "Keep alerts coming", kaBody: "Some phones pause apps in the background when unplugged. One or two steps and you're done.", ka1: "Let فَطِن run in the background", ka2: "Make sure فَطِن isn't in \"Sleeping apps\"", ka2Hint: "If فَطِن is in the list, remove it.", ka2Done: "Checked ✓", kaAllow: "Allow", kaOpen: "Open", kaDone: "Done ✓", kaTodo: "Needed", pManage: "Protection settings", pTest: "Send a test alert", pTestSent: "A test alert will arrive in 3 seconds…",
      simSms: "SMS", simWa: "WhatsApp", simMail: "Email",
      clipTitle: "You copied a link. Check it?", clipBtn: "Check",
      sTitle: "Your protection", sChecked: "Checked", sScam: "Scams", sSus: "Suspicious", sLatest: "Latest alerts",
      sNone: "No alerts yet.", sPrivate: "These numbers are stored on this phone only.", sReset: "Reset",
      vScam: "Scam", vSuspicious: "Suspicious", sAuto: "automatic", sManual: "manual",
    },
  };
  let lang = localStorage.getItem("fatin-lang") || "ar";
  const T = (k) => I18N[lang][k];
  let lastDemos = [];
  let lastText = null;

  function applyLang() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = T(el.dataset.i18n)));
    document.querySelectorAll("[data-i18n-html]").forEach((el) => (el.innerHTML = T(el.dataset.i18nHtml)));
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => (el.placeholder = T(el.dataset.i18nPlaceholder)));
    document.querySelectorAll("[data-i18n-title]").forEach((el) => (el.title = T(el.dataset.i18nTitle)));
    $("langBtn").textContent = lang === "ar" ? "EN" : "عربي";
    if (lastDemos.length) renderDemos(lastDemos);
    refreshProtection();
    renderStats();
    if (lastText && !$("result").classList.contains("hidden")) render(lastText, analyze(lastText));
  }

  function sevFromWeight(w) {
    return w >= 45 ? "critical" : w >= 25 ? "high" : w >= 12 ? "medium" : "low";
  }

  async function loadJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error("Failed to load " + url);
    return r.json();
  }

  async function init() {
    try {
      const [rules, model, demos] = await Promise.all([loadJSON("rules/fatin_rules.json"), loadJSON("model/fatin_model.json"), loadJSON("demo/demo_messages.json")]);
      state.engine = new FatinRules.RulesEngine(rules);
      state.clf = new FatinClassifier.Classifier(model);
      state.categories = rules.categories;
      const info = `Model ${model.format} · ${Object.keys(model.features).length.toLocaleString()} features · trained ${model.created} · rules v${rules.version}`;
      const showInfo = () => ($("modelInfo").textContent = info + (contextModel() ? " · AI model e5-small on-device" : ""));
      showInfo();
      if (window.FatinAndroid && $("webBanner")) $("webBanner").classList.add("hidden"); // the banner is for the web demo only
      setTimeout(showInfo, 3000); // the on-device AI model finishes loading about a second after start
      renderDemos(demos);
      $("checkBtn").disabled = !$("msg").value.trim();
      window.fatinAnalyze = analyze; // used by the Android wrapper
      const shared = new URLSearchParams(location.search).get("text");
      if (shared) {
        $("msg").value = shared;
        run();
      }
      $("checkBtn").disabled = !$("msg").value.trim(); // after any shared text is filled in
    } catch (e) {
      console.error(e);
      $("modelInfo").textContent = T("loadErr") + e.message;
    }
  }

  function analyze(text) {
    text = String(text).slice(0, MAX_TEXT); // keeps every regex fast on huge crafted input
    const t0 = performance.now();
    const ruleResult = state.engine.analyze(text);
    let clf = state.clf.predict(text);
    let params = state.clf.params;
    const parts = FatinScorer.windows(text); // long messages: read in windows, the highest probability counts
    let wordBest = clf.prob;
    for (const w of parts.slice(1)) wordBest = Math.max(wordBest, state.clf.predict(w).prob);
    // On the phone, the on-device context model (reads the whole sentence) is averaged with the word model.
    const ctx = contextModel();
    let mixed = -1;
    if (ctx) {
      const mw = ctx.mix_word ?? 0.5; // as on the phone's background check
      for (const w of parts) {
        const p = Number(native.txProb(w));
        if (!(p >= 0)) { mixed = -1; break; }
        mixed = Math.max(mixed, mw * (w === text ? clf.prob : state.clf.predict(w).prob) + (1 - mw) * p);
      }
    }
    if (mixed >= 0) {
      clf = { prob: mixed, top: clf.top };
      params = ctx;
    } else clf = { prob: wordBest, top: clf.top };
    const report = FatinScorer.buildReport(text, ruleResult, clf, params, state.categories, lang);
    report.ms = performance.now() - t0;
    report.w = params.w_classifier;
    report.model = params.model === "tx" ? "tx" : "tfidf";
    return report;
  }

  function renderDemos(demos) {
    lastDemos = demos;
    const list = $("demoList");
    list.innerHTML = "";
    for (const d of demos) {
      const b = document.createElement("button");
      b.type = "button";
      b.innerHTML = `${icon(demoIcon(d), "chip")}<span>${escapeHtml(lang === "ar" ? d.title_ar || d.title : d.title)}<small dir="auto">${escapeHtml(d.text.slice(0, 48))}…</small></span>`;
      b.addEventListener("click", () => {
        $("msg").value = d.text;
        $("checkBtn").disabled = false;
        list.closest("details").open = false; // fold the list away once one is picked
        run();
      });
      list.appendChild(b);
    }
  }

  // Inline SVG icons from the sprite in index.html.
  function icon(name, chipClass) {
    const svg = `<svg class="ic" aria-hidden="true"><use href="#i-${name}"/></svg>`;
    return chipClass ? `<span class="${chipClass}" aria-hidden="true">${svg}</span>` : svg;
  }
  function demoIcon(d) {
    const t = (d.title || "").toLowerCase();
    if (/otp|code/.test(t)) return "key";
    if (/bank/.test(t)) return "bank";
    if (/deliver|post/.test(t)) return "package";
    if (/absher|renewal/.test(t)) return "id";
    if (/prize/.test(t)) return "gift";
    if (/job/.test(t)) return "briefcase";
    return "chat";
  }

  // ---- Views and the bottom navigation ----
  function showView(name) {
    document.querySelectorAll("[data-view]").forEach((v) => v.classList.toggle("hidden", v.dataset.view !== name));
    document.querySelectorAll("[data-tab]").forEach((t) => {
      if (t.dataset.tab === name) t.setAttribute("aria-current", "page"); else t.removeAttribute("aria-current");
    });
  }
  document.querySelectorAll("[data-tab]").forEach((t) =>
    t.addEventListener("click", () => {
      showView(t.dataset.tab);
      window.scrollTo({ top: 0 });
    })
  );

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  const MAX_TEXT = 5000; // characters analyzed per message (same limit in rules/engine.py and FatinEngine.java)

  function run() {
    const text = $("msg").value.slice(0, MAX_TEXT);
    if (!text.trim() || !state.engine) return;
    const rep = analyze(text);
    showView("check");
    render(text, rep);
    recordCheck(rep.verdict, rep.score, text);
  }

  // ---- On-device stats (Android: native SharedPreferences; web: localStorage). Never uploaded. ----
  const STATS_KEY = "fatin-stats";
  function loadStats() {
    if (window.FatinAndroid && window.FatinAndroid.getStats) {
      try { return JSON.parse(window.FatinAndroid.getStats()); } catch (e) { /* fall through */ }
    }
    try { return JSON.parse(localStorage.getItem(STATS_KEY)) || null; } catch (e) { return null; }
  }
  function recordCheck(verdict, score, text) {
    if (window.FatinAndroid && window.FatinAndroid.recordManual) {
      window.FatinAndroid.recordManual(verdict, score, text);
    } else {
      const s = loadStats() || { checked: 0, scam: 0, suspicious: 0, alerts: [] };
      s.checked++;
      if (verdict === "scam") s.scam++;
      if (verdict === "suspicious") s.suspicious++;
      if (verdict !== "safe") {
        s.alerts.unshift({ time: Date.now(), source: "", verdict, score, text: text.replace(/\s+/g, " ").slice(0, 90), auto: false });
        s.alerts = s.alerts.slice(0, 15);
      }
      localStorage.setItem(STATS_KEY, JSON.stringify(s));
    }
    renderStats();
  }
  function timeAgo(t) {
    const m = Math.max(0, Math.round((Date.now() - t) / 60000));
    if (lang === "ar") return m < 1 ? "الآن" : m < 60 ? `قبل ${m} د` : m < 1440 ? `قبل ${Math.round(m / 60)} س` : `قبل ${Math.round(m / 1440)} يوم`;
    return m < 1 ? "now" : m < 60 ? `${m}m ago` : m < 1440 ? `${Math.round(m / 60)}h ago` : `${Math.round(m / 1440)}d ago`;
  }
  function renderStats() {
    const s = loadStats() || { checked: 0, scam: 0, suspicious: 0, alerts: [] };
    $("stChecked").textContent = s.checked;
    $("stScam").textContent = s.scam;
    $("stSus").textContent = s.suspicious;
    const ul = $("stAlerts");
    ul.innerHTML = "";
    if (!s.alerts || !s.alerts.length) {
      const li = document.createElement("li");
      li.className = "empty";
      li.textContent = T("sNone");
      ul.appendChild(li);
      return;
    }
    s.alerts.slice(0, 5).forEach((a) => {
      const li = document.createElement("li");
      li.className = "v-" + a.verdict;
      const head = document.createElement("div");
      head.className = "alert-head";
      const pill = document.createElement("span");
      pill.className = "mini-pill";
      pill.textContent = `${a.verdict === "scam" ? T("vScam") : T("vSuspicious")} · ${a.score}`;
      const meta = document.createElement("span");
      meta.className = "alert-meta";
      meta.textContent = [a.source || (a.auto ? T("sAuto") : T("sManual")), timeAgo(a.time)].join(" · ");
      head.append(pill, meta);
      const body = document.createElement("div");
      body.className = "alert-text";
      body.dir = "auto";
      body.textContent = a.text;
      li.append(head, body);
      li.addEventListener("click", () => { $("msg").value = a.text; run(); window.scrollTo({ top: 0, behavior: "smooth" }); });
      ul.appendChild(li);
    });
  }
  $("stReset").addEventListener("click", () => {
    if (window.FatinAndroid && window.FatinAndroid.resetStats) window.FatinAndroid.resetStats();
    localStorage.removeItem(STATS_KEY);
    renderStats();
  });

  function render(text, rep) {
    lastText = text;
    const res = $("result");
    res.classList.remove("hidden", "v-safe", "v-suspicious", "v-scam");
    res.classList.add("v-" + rep.verdict);
    $("verdictPill").innerHTML = icon(rep.verdict === "scam" ? "stop" : rep.verdict === "suspicious" ? "alert" : "shield-check") + `<span>${escapeHtml(rep.label)}</span>`;
    $("summary").textContent = rep.summary;
    animateScore(rep.score);

    // highlighted message
    let html = "";
    let pos = 0;
    rep.highlights.forEach((h, i) => {
      html += escapeHtml(text.slice(pos, h.s));
      html += `<mark class="sev-${sevFromWeight(h.weight)}" data-i="${i}" tabindex="0">${escapeHtml(text.slice(h.s, h.e))}</mark>`;
      pos = h.e;
    });
    html += escapeHtml(text.slice(pos));
    const box = $("highlighted");
    box.innerHTML = html;
    $("spanReason").classList.add("hidden");
    $("tapHint").classList.toggle("hidden", !rep.highlights.length);
    box.querySelectorAll("mark").forEach((m) => {
      const show = () => {
        const h = rep.highlights[+m.dataset.i];
        const r = $("spanReason");
        r.textContent = h.reasons.join(" ");
        r.classList.remove("hidden");
      };
      m.addEventListener("click", show);
      m.addEventListener("keydown", (e) => e.key === "Enter" && show());
    });

    // warning cards
    const wrap = $("warnings");
    wrap.innerHTML = "";
    if (!rep.warnings.length) wrap.innerHTML = `<div class="row safe flat">${icon("shield-check", "chip")}<h4>${T("noWarnTitle")}</h4></div>`;
    for (const w of rep.warnings) {
      const div = document.createElement("div");
      const sev = sevFromWeight(w.weight);
      div.className = "row sev-" + sev;
      // Title always visible; the explanation and the matched details fold open on tap.
      div.innerHTML = `<details><summary>${icon(sev === "low" ? "info" : "alert", "chip")}<h4>${escapeHtml(w.title)}</h4><svg class="ic chev" aria-hidden="true"><use href="#i-chevron"/></svg></summary><div class="row-more"><p>${escapeHtml(w.explanation)}</p><ul>${w.reasons.map((r) => `<li>${escapeHtml(r)}</li>`).join("")}</ul></div></details>`;
      wrap.appendChild(div);
    }
    const rb = $("reassureBlock");
    if (rep.reassurances.length && rep.verdict !== "scam") {
      rb.classList.remove("hidden");
      $("reassure").innerHTML = rep.reassurances.map((w) => `<div class="row safe flat">${icon("check", "chip")}<h4>${escapeHtml(w.title)}</h4></div>`).join("");
    } else rb.classList.add("hidden");

    $("tips").innerHTML = rep.tips.map((t) => `<li>${escapeHtml(t)}</li>`).join("");

    // technical details
    const urls = rep.urls.length ? rep.urls.map((u) => `<tr><td dir="ltr"><code>${escapeHtml(u.host)}</code></td><td dir="ltr">${u.flags.filter((f) => f !== "url_present").join(", ") || "—"}</td></tr>`).join("") : `<tr><td colspan="2">${T("tNoLinks")}</td></tr>`;
    const top = rep.classifier_top.filter((t) => t[1] > 0).slice(0, 6).map((t) => `<code>${escapeHtml(t[0].slice(2))}</code>`).join(" · ") || "—";
    const w = Math.round((rep.w ?? state.clf.params.w_classifier) * 100);
    $("techBody").innerHTML = `
      <table>
        <tr><td>${T("tClf")}</td><td dir="ltr"><b>${(rep.classifier_prob * 100).toFixed(1)}%</b></td></tr>
        <tr><td>${T("tRules")}</td><td dir="ltr"><b>${rep.rule_score.toFixed(1)}</b> / 100</td></tr>
        <tr><td>${T("tFinal")}</td><td><b>${rep.score}</b> = ${T("tFinalHow")(w)}</td></tr>
        <tr><td>${T("tTime")}</td><td dir="ltr">${rep.ms < 1 ? "<1" : Math.round(rep.ms)} ms</td></tr>
        <tr><td>${T("tModel")}</td><td>${T(rep.model === "tx" ? "mTx" : "mTfidf")}</td></tr>
        ${rep.model === "tx" ? "" : `<tr><td>${T("tCues")}</td><td dir="auto">${top}</td></tr>`}
      </table>
      <table><tr><td><b>${T("tLink")}</b></td><td><b>${T("tChecks")}</b></td></tr>${urls}</table>`;

    res.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function animateScore(target) {
    // The bar's cover shrinks to reveal the scale up to the score (transform only, so it stays smooth).
    $("riskCover").style.transform = `scaleX(${(100 - target) / 100})`;
    const num = $("scoreNum");
    const start = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - start) / 700);
      num.textContent = Math.round(target * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  $("msg").addEventListener("input", () => ($("checkBtn").disabled = !$("msg").value.trim()));
  $("checkBtn").addEventListener("click", run);
  $("clearBtn").addEventListener("click", () => {
    $("msg").value = "";
    $("checkBtn").disabled = true;
    $("result").classList.add("hidden");
    $("msg").focus();
  });
  $("pasteBtn").addEventListener("click", async () => {
    try {
      const t = await navigator.clipboard.readText();
      if (t) {
        $("msg").value = t;
        $("checkBtn").disabled = false;
        run();
      }
    } catch (e) {
      $("msg").focus();
    }
  });
  $("msg").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) run();
  });

  // ---- Android app only: automatic protection (notification listener) ----
  const native = window.FatinAndroid;
  let ctxParams = null;
  function contextModel() {
    if (ctxParams || !native || !native.txParams) return ctxParams;
    try { const j = native.txParams(); if (j) ctxParams = JSON.parse(j); } catch (e) { ctxParams = null; }
    return ctxParams;
  }
  function refreshProtection() {
    if (!native) return;
    const on = native.isProtectionOn();
    $("protectTab").classList.remove("hidden");
    const card = $("protectCard");
    card.classList.remove("hidden", "on", "off");
    card.classList.add(on ? "on" : "off");
    $("protectStatus").textContent = on ? T("pOn") : T("pOff");
    $("protectChip").textContent = on ? T("pChipOn") : T("pChipOff");
    $("protectBtn").textContent = on ? T("pManage") : T("pEnable");
    $("protectBtn").classList.toggle("primary", !on);
    $("protectBtn").classList.toggle("ghost", on);
    $("protectBtn").parentElement.classList.toggle("hidden", false);
    $("protectCard").querySelector(".chip").innerHTML = icon(on ? "shield-check" : "shield");
    const canCheck = !!native.isBatteryFree;
    $("keepAlive").classList.toggle("hidden", !on || !canCheck);
    if (on && canCheck) {
      const free = native.isBatteryFree();
      $("kaStep1").classList.toggle("done", free);
      $("kaState1").textContent = free ? T("kaDone") : T("kaTodo");
      $("kaBtn1").classList.toggle("hidden", free);
      $("kaStep2").classList.toggle("hidden", !(native.isSamsung && native.isSamsung()));
      const checked = localStorage.getItem("fatin.sleepChecked") === "1";
      $("kaStep2").classList.toggle("done", checked);
      $("kaState2").textContent = checked ? T("ka2Done") : T("ka2Hint");
    }
  }
  window.fatinNativeChanged = () => { refreshProtection(); renderStats(); };
  const SIM = {
    sms: ["رسائل SMS (تجربة)", "البريد السعودي: شحنتك معلقة بسبب عنوان غير مكتمل. ادفع 9 ريال رسوم إعادة التوصيل خلال ساعتين: https://bit.ly/spl-pay"],
    wa: ["واتساب (تجربة)", "هلا والله، هذا رقمي الجديد 🙏 جوالي خرب. ممكن تحول لي 1500 ريال ضروري الحين وأرجعها لك بكرة؟ وإذا وصلك كود على جوالك أرسله لي"],
    mail: ["Gmail (تجربة)", "Your Al Rajhi account has been suspended\nDear customer, unusual activity was detected. Verify your account within 24 hours to avoid permanent closure: http://alrajhi-verify-login.com/secure"],
  };
  if (native) {
    $("protectBtn").addEventListener("click", () => native.openProtectionSettings());
    $("kaBtn1").addEventListener("click", () => native.openBatterySettings && native.openBatterySettings());
    $("kaBtn2").addEventListener("click", () => {
      localStorage.setItem("fatin.sleepChecked", "1");
      if (native.openSleepingApps) native.openSleepingApps();
    });
    // Copied a link? Offer to check it (read only while the app is open; nothing is stored).
  let clipSeen = "";
  function checkClipboard() {
    if (!native || !native.getClipboardLink) return;
    const link = native.getClipboardLink();
    if (!link || link === clipSeen) return;
    clipSeen = link;
    $("clipLink").textContent = link;
    $("clipCard").classList.remove("hidden");
  }
  $("clipBtn").addEventListener("click", () => {
    $("clipCard").classList.add("hidden");
    $("msg").value = clipSeen;
    $("checkBtn").disabled = false;
    $("checkBtn").click();
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) checkClipboard(); });
  window.addEventListener("focus", checkClipboard);
  setTimeout(checkClipboard, 400);
    document.querySelectorAll("[data-sim]").forEach((b) =>
      b.addEventListener("click", () => {
        const [src, text] = SIM[b.dataset.sim];
        if (native.simulateFrom) native.simulateFrom(src, text); else native.simulateIncoming(text);
        $("simSent").classList.remove("hidden");
        setTimeout(() => { $("simSent").classList.add("hidden"); renderStats(); }, 4500);
      })
    );
  }

  $("themeBtn").addEventListener("click", () => window.FatinTheme && window.FatinTheme.toggle());

  $("langBtn").addEventListener("click", () => {
    lang = lang === "ar" ? "en" : "ar";
    localStorage.setItem("fatin-lang", lang);
    applyLang();
  });

  if (!native && "serviceWorker" in navigator && location.protocol !== "file:") {
    navigator.serviceWorker.register("sw.js").catch((e) => console.warn("SW failed", e));
  }
  applyLang();
  init();
})();
