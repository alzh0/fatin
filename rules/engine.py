"""فَطِن rules and link engine (Python reference implementation).

The same rule file (rules/fatin_rules.json) is interpreted by the JavaScript
engine in app/static/js/rules.js, which runs on the phone. Keep the two in sync:
tests/test_parity.py checks that both engines fire the same rules.
"""
from __future__ import annotations

import ipaddress
import json
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from pathlib import Path

RULES_PATH = Path(__file__).with_name("fatin_rules.json")

# --------------------------------------------------------------------------
# Normalization
# --------------------------------------------------------------------------
_LETTER_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
    "’": "'", "‘": "'", "ʼ": "'",
}
# Persian/Urdu look-alike letters scammers swap in to dodge word filters
_LETTER_MAP.update({"ی": "ي", "ې": "ي", "ے": "ي", "ک": "ك", "ڪ": "ك", "ھ": "ه", "ہ": "ه", "ۀ": "ه", "ۃ": "ه"})
# Cyrillic and Greek letters that look Latin (аbsher.sa). Read as Latin, but a link written with them is never
# official: extract_urls checks the original text and flags it.
HOMOGLYPHS = {"а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d",
              "ԛ": "q", "ԝ": "w", "һ": "h", "ӏ": "l", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h",
              "α": "a", "ο": "o", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ρ": "p", "τ": "t", "υ": "u", "χ": "x"}
_LETTER_MAP.update(HOMOGLYPHS)
for _i, _d in enumerate("٠١٢٣٤٥٦٧٨٩"):
    _LETTER_MAP[_d] = str(_i)
for _i, _d in enumerate("۰۱۲۳۴۵۶۷۸۹"):
    _LETTER_MAP[_d] = str(_i)

# Arabic diacritics (tashkeel), superscript alef, tatweel, zero-width chars
_DROP = set(chr(c) for c in range(0x064B, 0x0653)) | {"ٰ", "ـ", "‌", "‍", "‎", "‏", "؜", "﻿"}
_DROP |= {"\u200b", "\u2060", "\u00ad"}  # zero-width space, word joiner, soft hyphen
# direction marks and isolates, invisible operators, Mongolian vowel separator, variation selectors
_DROP |= {chr(c) for c in [*range(0x202A, 0x202F), *range(0x2061, 0x206A), 0x180E, *range(0xFE00, 0xFE10)]}

# Undo tricks that split words and links on purpose. Applied to the normalized text, keeping the index map.
_DEFANG = [
    (re.compile(r"hxxp"), "http"),
    (re.compile(r"(?<=[a-z0-9][.-])\n(?=[a-z0-9])"), ""),  # link broken after a dot or hyphen: tamara-\npay.site
    (re.compile(r"\[:\]"), ":"),
    (re.compile(r" ?[\[({] ?(?:\.|dot|نقطه) ?[\])}] ?"), "."),
    (re.compile(r"(?<=[a-z0-9]) +(?:dot|نقطه) +(?=(?:com|net|org|sa|info|ly|me|co|io|xyz|top|site|online|link|shop|app|cc)(?![a-z0-9]))"), "."),
]
_SPACED = [
    re.compile(r"(?<![\u0621-\u064a])[\u0621-\u064a](?: [\u0621-\u064a]){2,}(?![\u0621-\u064a])"),  # ا ل ر م ز
    re.compile(r"(?<![a-z0-9])[a-z](?: [a-z]){3,}(?![a-z0-9])"),  # v e r i f y
]


def _sub_with_map(s: str, idx: list[int], rx: re.Pattern, repl) -> tuple[str, list[int]]:
    out, oidx, last = [], [], 0
    for m in rx.finditer(s):
        out.append(s[last:m.start()])
        oidx += idx[last:m.start()]
        r = repl(m) if callable(repl) else repl
        out.append(r)
        oidx += [idx[m.start()]] * len(r) if m.end() > m.start() else []
        last = m.end()
    out.append(s[last:])
    oidx += idx[last:]
    return "".join(out), oidx


def _rejoin(s: str, idx: list[int]) -> tuple[str, list[int]]:
    for rx, rep in _DEFANG:
        s, idx = _sub_with_map(s, idx, rx, rep)
    for rx in _SPACED:
        # keep each letter's own position: drop only the spaces
        out, oidx, last = [], [], 0
        for m in rx.finditer(s):
            out.append(s[last:m.start()])
            oidx += idx[last:m.start()]
            for k in range(m.start(), m.end()):
                if s[k] != " ":
                    out.append(s[k])
                    oidx.append(idx[k])
            last = m.end()
        out.append(s[last:])
        oidx += idx[last:]
        s, idx = "".join(out), oidx
    return s, idx


def normalize_with_map(text: str) -> tuple[str, list[int]]:
    """Normalize text for matching and return (normalized, index_map).

    index_map[i] is the index in the ORIGINAL string of normalized char i,
    so spans found in the normalized text can be highlighted in the original.
    """
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(text):
        if ch in _DROP:
            continue
        piece = unicodedata.normalize("NFKC", ch)
        for c in piece:
            if c in _DROP:
                continue
            c = _LETTER_MAP.get(c, c).lower()
            for cc in c:
                out.append(cc)
                idx.append(i)
    return _rejoin("".join(out), idx)


def normalize(text: str) -> str:
    return normalize_with_map(text)[0]


def normalize_pattern(pattern: str) -> str:
    """Normalize Arabic letters inside a regex pattern (no lower-casing)."""
    return "".join(_LETTER_MAP.get(c, c) for c in pattern if c not in _DROP)


# --------------------------------------------------------------------------
# Pattern compilation (portable subset shared with JavaScript)
# --------------------------------------------------------------------------
_ASCII_B = r"(?:(?<![a-z0-9_])(?=[a-z0-9_])|(?<=[a-z0-9_])(?![a-z0-9_]))"
_AR_START = r"(?<![؀-ۿa-z0-9])(?:وال|بال|فال|لل|ال|و|ب|ل|ف)?"
_AR_END = r"(?![؀-ۿ])"


def compile_pattern(p: str) -> re.Pattern:
    p = normalize_pattern(p)
    p = p.replace(r"\b", _ASCII_B).replace("⟨", _AR_START).replace("⟩", _AR_END)
    return re.compile(p)


# --------------------------------------------------------------------------
# Data classes
# --------------------------------------------------------------------------
@dataclass
class Hit:
    rule_id: str
    category: str
    weight: float
    severity: str
    reason: str
    reason_ar: str = ""
    spans: list[tuple[int, int]] = field(default_factory=list)  # original-text spans
    matches: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["spans"] = [list(s) for s in self.spans]
        return d


@dataclass
class UrlInfo:
    raw: str
    host: str
    registered_domain: str
    span: tuple[int, int]
    flags: list[str]


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------
_TLD_HINT = r"(?:com|net|org|sa|info|me|cc|xyz|top|co|io|ly|gd|at|gl|ee|id|to|ws|pw|tk|ml|ga|cf|gq|link|site|online|shop|live|click|icu|buzz|vip|work|support|cfd|sbs|rest|fun|app|store|life|lol|best|today|services|help|center|ae|kw|qa|bh|om|eg|jo|uk|us|biz|cyou|monster|quest|tech|xn--[a-z0-9-]+)"
_URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"'،]+"
    r"|(?<![a-z0-9@._-])(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+" + _TLD_HINT + r"(?![a-z0-9-])(?:[/?#][^\s<>\"'،]*)?"
)
_TRAIL = ".,;:!?)]}>،؟»\"'*"
MAX_TEXT = 5000  # characters analyzed per message (same limit in app.js and FatinEngine.java)


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class RulesEngine:
    def __init__(self, path: Path | str = RULES_PATH):
        self.data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.categories = self.data["categories"]
        self.rules = []
        for r in self.data["rules"]:
            self.rules.append({**r, "_compiled": [compile_pattern(p) for p in r["patterns"]]})
        self.url_rules = self.data["url_rules"]
        self.combo_rules = self.data["combo_rules"]
        ud = self.data["url_data"]
        self.shorteners = set(ud["shorteners"])
        self.suspicious_tlds = set(ud["suspicious_tlds"])
        self.multi_suffixes = set(ud["multi_part_suffixes"])
        self.official_suffixes = tuple(ud["official_suffixes"])
        self.official_domains = set(ud["official_domains"])
        self.brands = ud["brands"]
        self.official_labels = {d.split(".")[0] for d in self.official_domains}
        self.known_sites = set(ud.get("known_sites", []))
        self.free_hosting = set(ud.get("free_hosting", []))
        self.bait_words = set(ud.get("bait_words", []))
        self.brand_affixes = set(ud.get("brand_affixes", []))
        # place names that contain a brand (riyadh holds "riyad", the bank): taken out before the brand check
        self.brand_safe = sorted(ud.get("brand_safe_words", []), key=len, reverse=True)
        self.long_kws = [kw for kws in self.brands.values() for kw in kws if len(kw) >= 5]

    # ---------------- URL analysis ----------------
    def registered_domain(self, host: str) -> str:
        parts = host.split(".")
        if len(parts) >= 3 and ".".join(parts[-2:]) in self.multi_suffixes:
            return ".".join(parts[-3:])
        return ".".join(parts[-2:])

    def is_official(self, host: str) -> bool:
        # Letters from other alphabets (e.g. Cyrillic "у" for "y") are never an official address.
        if not host.isascii():
            return False
        reg = self.registered_domain(host)
        if reg in self.official_domains or host in self.official_domains:
            return True
        return any(host == s or host.endswith("." + s) for s in self.official_suffixes)

    def _ends_with(self, host: str, domains: set[str]) -> bool:
        return any(host == d or host.endswith("." + d) for d in domains)

    def _short_kw_hit(self, t: str, kw: str) -> bool:
        # A short name (stc, spl, sab...) counts only alone or glued to digits or a bait affix (stcpay, mystc,
        # spl-fee), so ordinary words that merely start with it (sabq, splash) are not taken for the brand.
        if t == kw:
            return True
        if t.startswith(kw):
            rest = t[len(kw):]
        elif t.endswith(kw):
            rest = t[:-len(kw)]
        else:
            return False
        return rest.isdigit() or rest in self.brand_affixes

    def _brand_hit(self, host: str, reg: str) -> str | None:
        for w in self.brand_safe:
            host, reg = host.replace(w, "-"), reg.replace(w, "-")
        tokens = re.split(r"[.\-_]", host)
        for brand, kws in self.brands.items():
            for kw in kws:
                if len(kw) <= 4:
                    if any(self._short_kw_hit(t, kw) for t in tokens):
                        return brand
                elif kw in host:
                    return brand
        # typo-squatting: registered label close to an official label
        label = reg.split(".")[0]
        if len(label) >= 5:
            for off in self.official_labels:
                if len(off) >= 5 and label != off and _levenshtein(label, off) <= 2:
                    return off
        # one letter off a brand inside a longer address: amazom-delivery.com
        for t in tokens:
            if len(t) >= 5:
                for kw in self.long_kws:
                    if abs(len(t) - len(kw)) <= 1 and _levenshtein(t, kw) == 1:
                        return kw
        return None

    @staticmethod
    def _random_label(label: str) -> bool:
        """Throwaway-looking name: many digits (dash72635, trk-8812734) or letters and digits mixed (qw7k2x)."""
        kinds = [c in "0123456789" for c in label if c in "0123456789abcdefghijklmnopqrstuvwxyz"]
        digits = sum(kinds)
        if digits >= 4:
            return True
        switches = sum(1 for a, b in zip(kinds, kinds[1:]) if a != b)
        return digits >= 2 and switches >= 3

    def analyze_url(self, raw: str) -> tuple[str, str, list[str]]:
        s = raw
        flags: list[str] = ["url_present"]
        if s.startswith("http://"):
            flags.append("url_no_https")
        s = re.sub(r"^https?://", "", s)
        m = re.match(r"([^/?#]*)(.*)", s, re.S)
        authority, path = m.group(1), m.group(2).lower()
        # https://absher.sa@evil.com: the browser goes to evil.com, the part before @ is only decoration
        at_trick = "@" in authority and "." in authority.split("@")[0]
        host = authority.split("@")[-1].split(":")[0].strip(".")
        if host.startswith("www."):
            host = host[4:]
        reg = self.registered_domain(host)
        try:
            ipaddress.ip_address(host)
            flags.append("url_ip_host")
            if at_trick:
                flags.append("url_at_trick")
            return host, host, flags
        except ValueError:
            pass
        if self.is_official(host):
            flags.append("url_official")
            return host, reg, flags
        if not at_trick and host.isascii() and self._ends_with(host, self.known_sites):
            flags.append("url_known_site")
            return host, reg, flags
        if at_trick:
            flags.append("url_at_trick")
        if host in self.shorteners or reg in self.shorteners:
            flags.append("url_shortener")
            return host, reg, flags
        if "xn--" in host or not host.isascii():
            flags.append("url_punycode")
        if self._brand_hit(host, reg):
            flags.append("url_lookalike")
        free = self._ends_with(host, self.free_hosting)
        if free:
            flags.append("url_free_hosting")
        site_label = host[: -len(reg) - 1].split(".")[-1] if free and host != reg else reg.split(".")[0]
        if self._random_label(site_label):
            flags.append("url_random_domain")
        tokens = re.split(r"[.\-_]", host)
        if any(t in self.bait_words for t in tokens):
            flags.append("url_bait_words")
        if path and any(re.search(r"(?<![a-z0-9-])" + re.escape(d) + r"(?![a-z0-9-])", path) for d in self.official_domains):
            flags.append("url_brand_in_path")
        tld = host.rsplit(".", 1)[-1]
        if tld in self.suspicious_tlds:
            flags.append("url_suspicious_tld")
        if host.count(".") >= 3 or host.count("-") >= 2:
            flags.append("url_many_subdomains")
        return host, reg, flags

    def extract_urls(self, norm: str, idx: list[int], text: str = "") -> list[UrlInfo]:
        urls = []
        for m in _URL_RE.finditer(norm):
            raw = m.group(0)
            end = m.end()
            while raw and raw[-1] in _TRAIL:
                raw = raw[:-1]
                end -= 1
            if not raw or "." not in raw:
                continue
            host, reg, flags = self.analyze_url(raw)
            span = (idx[m.start()], idx[end - 1] + 1)
            if any(c in HOMOGLYPHS for c in text[span[0]:span[1]].lower()):
                flags = [f for f in flags if f != "url_official"] + (["url_punycode"] if "url_punycode" not in flags else [])
            urls.append(UrlInfo(raw, host, reg, span, flags))
        return urls

    # ---------------- main entry ----------------
    def analyze(self, text: str, channel: str | None = None, sender: str | None = None) -> dict:
        """channel ("sms", "whatsapp", ...) and sender (number or sender name) come from the phone's background
        check; sender rules can only ADD risk, because a sender name can be faked."""
        text = text[:MAX_TEXT]  # scam signs come early; a cap keeps every regex fast on huge crafted input
        norm, idx = normalize_with_map(text)
        hits: dict[str, Hit] = {}

        def add(rule_id, meta, span, matched):
            h = hits.get(rule_id)
            if h is None:
                h = hits[rule_id] = Hit(rule_id, meta["category"], meta["weight"], meta["severity"], meta["reason"], meta.get("reason_ar", ""))
            if span and span not in h.spans:
                h.spans.append(span)
                h.matches.append(matched)

        for r in self.rules:
            for rx in r["_compiled"]:
                for m in rx.finditer(norm):
                    if m.end() <= m.start():
                        continue
                    span = (idx[m.start()], idx[m.end() - 1] + 1)
                    add(r["id"], r, span, text[span[0]:span[1]])

        urls = self.extract_urls(norm, idx, text)
        for u in urls:
            for f in u.flags:
                add(f, self.url_rules[f], u.span, text[u.span[0]:u.span[1]])

        fired = set(hits)
        for c in self.combo_rules:
            if all(any(r in fired for r in group) for group in c["all_of"]) and not any(r in fired for r in c.get("none_of", [])):
                add(c["id"], c, None, "")

        if channel and sender:
            fired = set(hits)
            kind = "phone_number" if is_phone_number(sender) else "name"
            for s in self.data.get("sender_rules", []):
                if channel in s["channels"] and s["sender"] == kind and any(r in fired for r in s["any_of"]):
                    add(s["id"], s, None, "")

        ordered = sorted(hits.values(), key=lambda h: -h.weight)
        return {
            "normalized": norm,
            "hits": [h.to_dict() for h in ordered],
            "urls": [{"raw": u.raw, "host": u.host, "registered_domain": u.registered_domain, "span": list(u.span), "flags": u.flags} for u in urls],
        }


_PHONE_STRIP = re.compile(r"[\s\-().\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_PHONE = re.compile(r"\+?[0-9]{7,15}")


def is_phone_number(sender: str) -> bool:
    """A plain number (not a registered sender name like STC or AlRajhiBank, and not a saved contact's name)."""
    s = _PHONE_STRIP.sub("", sender).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789"))
    return bool(_PHONE.fullmatch(s))


_ENGINE: RulesEngine | None = None


def get_engine() -> RulesEngine:
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = RulesEngine()
    return _ENGINE


def analyze(text: str, channel: str | None = None, sender: str | None = None) -> dict:
    return get_engine().analyze(text, channel, sender)


def rule_score(hits: list[dict]) -> float:
    """Combine rule weights into 0..100 using noisy-OR for positive weights,
    then subtract safe signals."""
    keep = 1.0
    neg = 0.0
    for h in hits:
        w = h["weight"]
        if w > 0:
            keep *= 1 - min(w, 95) / 100.0
        else:
            neg += -w
    return max(0.0, min(100.0, (1 - keep) * 100 - neg))


if __name__ == "__main__":
    import sys
    msg = " ".join(sys.argv[1:]) or "عاجل: حسابك في بنك البلاد بيتجمد! ارسل رمز التحقق اللي وصلك"
    res = analyze(msg)
    print(json.dumps({"rule_score": rule_score(res["hits"]), **res}, ensure_ascii=False, indent=2))
