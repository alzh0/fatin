/* فَطِن website: language toggle, the try-it box (rules + word model, all in the browser), reveal on scroll and the dock. */
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  let lang = "en";
  let engine = null, clf = null, categories = null, lastText = "";

  const SAMPLES = [
    "البنك: عميلنا العزيز، حسابك بيتجمد خلال 24 ساعة. حدّث بياناتك وأرسل رمز التحقق اللي يوصلك عبر الرابط: http://bank-update.top/login",
    "Parcel delivery: your parcel is on hold due to an incomplete address. Pay 9 SAR redelivery fee within 2 hours: https://bit.ly/pay-parcel",
    "رمز التحقق الخاص بك هو 482916 لعملية شراء بقيمة 230 ريال لدى جرير. لا تشارك هذا الرمز مع أي شخص.",
    "هلا والله، وصلت البيت؟ لا تنسى تجيب الخبز معك وانت جاي، أبوي يسأل عنك",
  ];
  const VERDICT = { en: { safe: "Safe", suspicious: "Suspicious", scam: "Scam" }, ar: { safe: "آمنة", suspicious: "مشبوهة", scam: "احتيال" } };

  function setLang(l) {
    lang = l;
    const html = document.documentElement;
    html.lang = l; html.dir = l === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-en]").forEach((el) => { el.textContent = el.dataset[l] || el.dataset.en; });
    document.querySelectorAll("[data-ph-en]").forEach((el) => { el.placeholder = l === "ar" ? el.dataset.phAr : el.dataset.phEn; });
    try { localStorage.setItem("fatin-site-lang", l); } catch (e) {}
    if (lastText) check(lastText);
  }

  async function loadJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error(url); return r.json(); }

  function highlight(text, spans) {
    const frag = document.createDocumentFragment();
    let pos = 0;
    for (const sp of spans || []) {
      if (sp.s < pos) continue;
      frag.appendChild(document.createTextNode(text.slice(pos, sp.s)));
      const m = document.createElement("mark");
      m.textContent = text.slice(sp.s, sp.e);
      if (sp.reasons) m.title = sp.reasons.join(" · ");
      frag.appendChild(m);
      pos = sp.e;
    }
    frag.appendChild(document.createTextNode(text.slice(pos)));
    return frag;
  }

  function check(text) {
    text = String(text).slice(0, 5000); // same per-message limit as the app; keeps every regex fast
    if (!engine || !text.trim()) return;
    lastText = text;
    const rules = engine.analyze(text);
    let c = clf.predict(text);
    let best = c.prob;
    for (const w of FatinScorer.windows(text).slice(1)) best = Math.max(best, clf.predict(w).prob);
    const r = FatinScorer.buildReport(text, rules, { prob: best, top: c.top }, clf.params, categories, lang);
    const body = $("resultBody");
    $("resultEmpty").classList.add("hidden");
    body.classList.remove("hidden");
    $("result").className = "card result v-" + r.verdict;
    $("vLabel").textContent = VERDICT[lang][r.verdict] || r.label;
    $("vScore").textContent = r.score + "/100";
    $("vSummary").textContent = r.summary;
    const view = $("vText"); view.textContent = ""; view.appendChild(highlight(text, r.highlights));
    const ul = $("vReasons"); ul.textContent = "";
    for (const w of r.warnings.slice(0, 4)) {
      const li = document.createElement("li");
      const b = document.createElement("b"); b.textContent = w.title; li.appendChild(b);
      li.appendChild(document.createTextNode(w.explanation || ""));
      ul.appendChild(li);
    }
    $("vTip").textContent = r.tips[0] || "";
  }

  async function init() {
    let saved = null;
    try { saved = localStorage.getItem("fatin-site-lang"); } catch (e) {}
    setLang(saved === "ar" ? "ar" : "en");
    $("langBtn").addEventListener("click", () => setLang(lang === "ar" ? "en" : "ar"));
    // Reveal cards as they scroll in, and mark the dock item for the section in view (as on alialzhrani.com).
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((es) => es.forEach((e) => {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      }), { threshold: 0.08 });
      document.querySelectorAll("main .card, .sec > .label, .sec > h2, .sec > .lead-s").forEach((el) => { el.classList.add("reveal"); io.observe(el); });
      const links = [...document.querySelectorAll(".dock a")];
      const spy = new IntersectionObserver((es) => es.forEach((e) => {
        if (e.isIntersecting) links.forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + e.target.id));
      }), { rootMargin: "-45% 0px -50% 0px" });
      ["try", "how", "results", "why"].forEach((id) => spy.observe($(id)));
    }
    document.querySelectorAll("[data-sample]").forEach((b) => b.addEventListener("click", () => {
      $("msg").value = SAMPLES[+b.dataset.sample]; check($("msg").value);
    }));
    $("checkBtn").addEventListener("click", () => check($("msg").value));
    $("msg").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) check($("msg").value); });
    try {
      const [rules, model] = await Promise.all([loadJSON("try/rules/fatin_rules.json"), loadJSON("try/model/fatin_model.json")]);
      engine = new FatinRules.RulesEngine(rules);
      clf = new FatinClassifier.Classifier(model);
      categories = rules.categories;
    } catch (e) {
      $("resultEmpty").textContent = "Could not load the model: " + e.message;
    }
  }
  init();
})();
