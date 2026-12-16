/* فَطِن rules and link engine (JavaScript, runs fully on-device).
 * Mirrors rules/engine.py and interprets the same rules/fatin_rules.json.
 * Spans are UTF-16 indices into the ORIGINAL text (what the DOM uses).
 */
(function (root) {
  "use strict";

  // ------------------------------------------------------------ normalization
  const LETTER_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
    "’": "'", "‘": "'", "ʼ": "'",
  };
  // Persian/Urdu look-alike letters scammers swap in to dodge word filters
  Object.assign(LETTER_MAP, { "ی": "ي", "ې": "ي", "ے": "ي", "ک": "ك", "ڪ": "ك", "ھ": "ه", "ہ": "ه", "ۀ": "ه", "ۃ": "ه" });
  // Cyrillic and Greek letters that look Latin: read as Latin, but a link written with them is never official.
  const HOMOGLYPHS = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d",
    "ԛ": "q", "ԝ": "w", "һ": "h", "ӏ": "l", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h",
    "α": "a", "ο": "o", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
  };
  Object.assign(LETTER_MAP, HOMOGLYPHS);
  "٠١٢٣٤٥٦٧٨٩".split("").forEach((d, i) => (LETTER_MAP[d] = String(i)));
  "۰۱۲۳۴۵۶۷۸۹".split("").forEach((d, i) => (LETTER_MAP[d] = String(i)));

  const DROP = new Set(["ٰ", "ـ", "‌", "‍", "‎", "‏", "؜", "﻿"]);
  ["\u200b", "\u2060", "\u00ad"].forEach((c) => DROP.add(c)); // zero-width space, word joiner, soft hyphen
  for (let c = 0x064b; c < 0x0653; c++) DROP.add(String.fromCharCode(c));
  // direction marks and isolates, invisible operators, Mongolian vowel separator, variation selectors
  for (const [a, b] of [[0x202a, 0x202f], [0x2061, 0x206a], [0x180e, 0x180f], [0xfe00, 0xfe10]]) for (let c = a; c < b; c++) DROP.add(String.fromCharCode(c));

  // Undo tricks that split words and links on purpose (mirrors _DEFANG/_SPACED in rules/engine.py).
  const DEFANG = [
    [/hxxp/g, "http"],
    [/(?<=[a-z0-9][.-])\n(?=[a-z0-9])/g, ""],
    [/\[:\]/g, ":"],
    [/ ?[\[({] ?(?:\.|dot|نقطه) ?[\])}] ?/g, "."],
    [/(?<=[a-z0-9]) +(?:dot|نقطه) +(?=(?:com|net|org|sa|info|ly|me|co|io|xyz|top|site|online|link|shop|app|cc)(?![a-z0-9]))/g, "."],
  ];
  const SPACED = [/(?<![\u0621-\u064a])[\u0621-\u064a](?: [\u0621-\u064a]){2,}(?![\u0621-\u064a])/g, /(?<![a-z0-9])[a-z](?: [a-z]){3,}(?![a-z0-9])/g];

  function rejoin(norm, start, end) {
    let s = norm, st = start, en = end;
    const pass = (rx, keep) => {
      let out = "", os = [], oe = [], last = 0, m;
      rx.lastIndex = 0;
      while ((m = rx.exec(s)) !== null) {
        if (m[0].length === 0) { rx.lastIndex++; continue; }
        out += s.slice(last, m.index); os.push(...st.slice(last, m.index)); oe.push(...en.slice(last, m.index));
        const r = keep(m);
        for (const [ch, k] of r) { out += ch; os.push(st[k]); oe.push(en[k]); }
        last = m.index + m[0].length;
      }
      out += s.slice(last); os.push(...st.slice(last)); oe.push(...en.slice(last));
      s = out; st = os; en = oe;
    };
    for (const [rx, rep] of DEFANG) pass(rx, (m) => [...rep].map((ch) => [ch, m.index]));
    for (const rx of SPACED) pass(rx, (m) => [...m[0]].map((ch, k) => [ch, m.index + k]).filter(([ch]) => ch !== " "));
    return { norm: s, start: st, end: en };
  }

  /** Returns {norm, start[], end[]} where start/end map each normalized
   *  UTF-16 unit back to the original string. */
  function normalizeWithMap(text) {
    let out = "";
    const start = [];
    const end = [];
    let i = 0;
    for (const ch of text) {
      const s = i;
      const e = i + ch.length;
      i = e;
      if (DROP.has(ch)) continue;
      const piece = ch.normalize("NFKC");
      for (const c0 of piece) {
        if (DROP.has(c0)) continue;
        const c = (LETTER_MAP[c0] || c0).toLowerCase();
        for (let k = 0; k < c.length; k++) {
          out += c[k];
          start.push(s);
          end.push(e);
        }
      }
    }
    return rejoin(out, start, end);
  }

  function normalize(text) {
    return normalizeWithMap(text).norm;
  }

  function normalizePattern(p) {
    let out = "";
    for (const c of p) {
      if (DROP.has(c)) continue;
      out += LETTER_MAP[c] || c;
    }
    return out;
  }

  // ------------------------------------------------------------ compilation
  const ASCII_B = "(?:(?<![a-z0-9_])(?=[a-z0-9_])|(?<=[a-z0-9_])(?![a-z0-9_]))";
  const AR_START = "(?<![\\u0600-\\u06FFa-z0-9])(?:وال|بال|فال|لل|ال|و|ب|ل|ف)?";
  const AR_END = "(?![\\u0600-\\u06FF])";

  function compilePattern(p) {
    p = normalizePattern(p).split("\\b").join(ASCII_B).split("⟨").join(AR_START).split("⟩").join(AR_END);
    return new RegExp(p, "gu");
  }

  const TLD_HINT = "(?:com|net|org|sa|info|me|cc|xyz|top|co|io|ly|gd|at|gl|ee|id|to|ws|pw|tk|ml|ga|cf|gq|link|site|online|shop|live|click|icu|buzz|vip|work|support|cfd|sbs|rest|fun|app|store|life|lol|best|today|services|help|center|ae|kw|qa|bh|om|eg|jo|uk|us|biz|cyou|monster|quest|tech|xn--[a-z0-9-]+)";
  const URL_RE_SRC =
    "(?:https?://|www\\.)[^\\s<>\"'،]+" +
    "|(?<![a-z0-9@._-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)+" + TLD_HINT + "(?![a-z0-9-])(?:[/?#][^\\s<>\"'،]*)?";
  const TRAIL = ".,;:!?)]}>،؟»\"'*";

  function levenshtein(a, b) {
    if (a === b) return 0;
    let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i];
      for (let j = 1; j <= b.length; j++) {
        cur.push(Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] !== b[j - 1] ? 1 : 0)));
      }
      prev = cur;
    }
    return prev[b.length];
  }

  // ------------------------------------------------------------ engine
  class RulesEngine {
    constructor(data) {
      this.data = data;
      this.categories = data.categories;
      this.rules = data.rules.map((r) => Object.assign({}, r, { _compiled: r.patterns.map(compilePattern) }));
      this.urlRules = data.url_rules;
      this.comboRules = data.combo_rules;
      const ud = data.url_data;
      this.shorteners = new Set(ud.shorteners);
      this.suspiciousTlds = new Set(ud.suspicious_tlds);
      this.multiSuffixes = new Set(ud.multi_part_suffixes);
      this.officialSuffixes = ud.official_suffixes;
      this.officialDomains = new Set(ud.official_domains);
      this.brands = ud.brands;
      this.officialLabels = new Set(ud.official_domains.map((d) => d.split(".")[0]));
      this.knownSites = ud.known_sites || [];
      this.freeHosting = ud.free_hosting || [];
      this.baitWords = new Set(ud.bait_words || []);
      this.brandAffixes = new Set(ud.brand_affixes || []);
      this.brandSafe = [...(ud.brand_safe_words || [])].sort((a, b) => b.length - a.length);
      this.longKws = Object.values(this.brands).flat().filter((kw) => kw.length >= 5);
    }

    registeredDomain(host) {
      const parts = host.split(".");
      if (parts.length >= 3 && this.multiSuffixes.has(parts.slice(-2).join("."))) return parts.slice(-3).join(".");
      return parts.slice(-2).join(".");
    }

    isOfficial(host) {
      // Letters from other alphabets (e.g. Cyrillic "у" for "y") are never an official address.
      if (/[^\x00-\x7f]/.test(host)) return false;
      const reg = this.registeredDomain(host);
      if (this.officialDomains.has(reg) || this.officialDomains.has(host)) return true;
      return this.officialSuffixes.some((s) => host === s || host.endsWith("." + s));
    }

    endsWith(host, domains) {
      return domains.some((d) => host === d || host.endsWith("." + d));
    }

    shortKwHit(t, kw) {
      // A short name (stc, spl, sab...) counts only alone or glued to digits or a bait affix (stcpay, mystc).
      if (t === kw) return true;
      let rest;
      if (t.startsWith(kw)) rest = t.slice(kw.length);
      else if (t.endsWith(kw)) rest = t.slice(0, t.length - kw.length);
      else return false;
      return /^\d+$/.test(rest) || this.brandAffixes.has(rest);
    }

    brandHit(host, reg) {
      for (const w of this.brandSafe) {
        host = host.split(w).join("-");
        reg = reg.split(w).join("-");
      }
      const tokens = host.split(/[.\-_]/);
      for (const brand of Object.keys(this.brands)) {
        for (const kw of this.brands[brand]) {
          if (kw.length <= 4) {
            if (tokens.some((t) => this.shortKwHit(t, kw))) return brand;
          } else if (host.includes(kw)) return brand;
        }
      }
      const label = reg.split(".")[0];
      if (label.length >= 5) {
        for (const off of this.officialLabels) {
          if (off.length >= 5 && label !== off && levenshtein(label, off) <= 2) return off;
        }
      }
      for (const t of tokens) {
        if (t.length < 5) continue;
        for (const kw of this.longKws) {
          if (Math.abs(t.length - kw.length) <= 1 && levenshtein(t, kw) === 1) return kw;
        }
      }
      return null;
    }

    static randomLabel(label) {
      const digits = (label.match(/[0-9]/g) || []).length;
      if (digits >= 4) return true;
      const kinds = [...label].filter((c) => /[a-z0-9]/i.test(c)).map((c) => /[0-9]/.test(c));
      let switches = 0;
      for (let i = 1; i < kinds.length; i++) if (kinds[i] !== kinds[i - 1]) switches++;
      return digits >= 2 && switches >= 3;
    }

    analyzeUrl(raw) {
      let s = raw;
      const flags = ["url_present"];
      if (s.startsWith("http://")) flags.push("url_no_https");
      s = s.replace(/^https?:\/\//, "");
      const m = /^([^/?#]*)([\s\S]*)$/.exec(s);
      const authority = m[1];
      const path = m[2].toLowerCase();
      // https://absher.sa@evil.com: the browser goes to evil.com, the part before @ is only decoration
      const atTrick = authority.includes("@") && authority.split("@")[0].includes(".");
      let host = authority.split("@").pop().split(":")[0].replace(/^\.+|\.+$/g, "");
      if (host.startsWith("www.")) host = host.slice(4);
      const reg = this.registeredDomain(host);
      if (/^\d{1,3}(\.\d{1,3}){3}$/.test(host) && host.split(".").every((o) => +o <= 255)) {
        flags.push("url_ip_host");
        if (atTrick) flags.push("url_at_trick");
        return { host, reg: host, flags };
      }
      if (this.isOfficial(host)) {
        flags.push("url_official");
        return { host, reg, flags };
      }
      const ascii = !/[^\x00-\x7f]/.test(host);
      if (!atTrick && ascii && this.endsWith(host, this.knownSites)) {
        flags.push("url_known_site");
        return { host, reg, flags };
      }
      if (atTrick) flags.push("url_at_trick");
      if (this.shorteners.has(host) || this.shorteners.has(reg)) {
        flags.push("url_shortener");
        return { host, reg, flags };
      }
      if (host.includes("xn--") || !ascii) flags.push("url_punycode");
      if (this.brandHit(host, reg)) flags.push("url_lookalike");
      const free = this.endsWith(host, this.freeHosting);
      if (free) flags.push("url_free_hosting");
      const siteLabel = free && host !== reg ? host.slice(0, host.length - reg.length - 1).split(".").pop() : reg.split(".")[0];
      if (RulesEngine.randomLabel(siteLabel)) flags.push("url_random_domain");
      if (host.split(/[.\-_]/).some((t) => this.baitWords.has(t))) flags.push("url_bait_words");
      if (path && [...this.officialDomains].some((d) => new RegExp("(?<![a-z0-9-])" + d.replace(/\./g, "\\.") + "(?![a-z0-9-])").test(path)))
        flags.push("url_brand_in_path");
      const tld = host.split(".").pop();
      if (this.suspiciousTlds.has(tld)) flags.push("url_suspicious_tld");
      if ((host.match(/\./g) || []).length >= 3 || (host.match(/-/g) || []).length >= 2) flags.push("url_many_subdomains");
      return { host, reg, flags };
    }

    extractUrls(norm, start, end, text) {
      const urls = [];
      const re = new RegExp(URL_RE_SRC, "gu");
      let m;
      while ((m = re.exec(norm)) !== null) {
        let raw = m[0];
        let e = m.index + raw.length;
        while (raw && TRAIL.includes(raw[raw.length - 1])) {
          raw = raw.slice(0, -1);
          e -= 1;
        }
        if (!raw || !raw.includes(".")) continue;
        const a = this.analyzeUrl(raw);
        if (text && [...text.slice(start[m.index], end[e - 1]).toLowerCase()].some((c) => c in HOMOGLYPHS)) {
          a.flags = a.flags.filter((f) => f !== "url_official");
          if (!a.flags.includes("url_punycode")) a.flags.push("url_punycode");
        }
        urls.push({ raw, host: a.host, registered_domain: a.reg, span: [start[m.index], end[e - 1]], flags: a.flags });
      }
      return urls;
    }

    analyze(text) {
      const { norm, start, end } = normalizeWithMap(text);
      const hits = new Map();
      const add = (id, meta, span) => {
        let h = hits.get(id);
        if (!h) {
          h = { rule_id: id, category: meta.category, weight: meta.weight, severity: meta.severity, reason: meta.reason, reason_ar: meta.reason_ar || "", spans: [], matches: [] };
          hits.set(id, h);
        }
        if (span && !h.spans.some((x) => x[0] === span[0] && x[1] === span[1])) {
          h.spans.push(span);
          h.matches.push(text.slice(span[0], span[1]));
        }
      };

      for (const r of this.rules) {
        for (const rx of r._compiled) {
          rx.lastIndex = 0;
          let m;
          while ((m = rx.exec(norm)) !== null) {
            if (m[0].length === 0) {
              rx.lastIndex++;
              continue;
            }
            add(r.id, r, [start[m.index], end[m.index + m[0].length - 1]]);
          }
        }
      }

      const urls = this.extractUrls(norm, start, end, text);
      for (const u of urls) for (const f of u.flags) add(f, this.urlRules[f], u.span);

      const fired = new Set(hits.keys());
      for (const c of this.comboRules) {
        const ok = c.all_of.every((g) => g.some((r) => fired.has(r))) && !(c.none_of || []).some((r) => fired.has(r));
        if (ok) add(c.id, c, null);
      }

      const ordered = Array.from(hits.values()).sort((a, b) => b.weight - a.weight);
      return { normalized: norm, hits: ordered, urls };
    }
  }

  function ruleScore(hits) {
    let keep = 1;
    let neg = 0;
    for (const h of hits) {
      if (h.weight > 0) keep *= 1 - Math.min(h.weight, 95) / 100;
      else neg += -h.weight;
    }
    return Math.max(0, Math.min(100, (1 - keep) * 100 - neg));
  }

  const api = { RulesEngine, normalize, normalizeWithMap, ruleScore };
  root.FatinRules = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : this);
