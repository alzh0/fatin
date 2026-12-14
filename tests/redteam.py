"""Red-team: evasion tricks a scammer would use to slip past a filter on purpose.

tests/robustness.py covers messy writing (typos, emoji, diacritics). This file goes further, with tricks that only
make sense as deliberate evasion: letters split by spaces or dots, invisible and direction characters, look-alike
letters from other alphabets, defanged links ("stc-pay dot com", hxxp, [.]), links split across lines, a scam buried
in a very long harmless message, plus inputs that must not crash (empty, only spaces, only emoji, 20,000 characters).

    python -m tests.redteam      -> prints a table and writes docs/redteam.md
"""
import random
import re

from tests.robustness import ROOT, get_scorer, load_sets

AR_LETTER = r"[ء-ي]"
KEYWORDS = ["تحديث", "بياناتك", "الرمز", "رمز", "رابط", "الرابط", "مخالفة", "حسابك", "ايقاف", "إيقاف", "جائزة", "تهانينا",
            "verify", "account", "code", "password", "update", "suspended", "prize", "click", "link"]


def _keywords(t, fn):
    out = t
    for k in KEYWORDS:
        out = re.sub(re.escape(k), lambda m: fn(m.group(0)), out, flags=re.I)
    return out


def spaced_letters(t, rng):
    return _keywords(t, lambda w: " ".join(w))


def dotted_letters(t, rng):
    return _keywords(t, lambda w: ".".join(w))


INVISIBLE = ["​", "‌", "‍", "⁠", "⁦", "⁩", "‪", "‬", "᠎", "️", "­", "؜"]


def invisible_mix(t, rng):
    return "".join(c + (rng.choice(INVISIBLE) if c.isalpha() and rng.random() < 0.3 else "") for c in t)


LATIN_TO_CYR = {"a": "а", "e": "е", "o": "о", "p": "р", "c": "с", "x": "х", "y": "у", "i": "і"}
URL = re.compile(r"(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/\S*)?", re.I)


def homoglyph_links(t, rng):
    """Swap some Latin letters in links for Cyrillic twins (аbsher.sa)."""
    return URL.sub(lambda m: "".join(LATIN_TO_CYR.get(c, c) if rng.random() < 0.4 else c for c in m.group(0)), t)


def persian_letters(t, rng):
    """Persian/Urdu look-alikes: ی for ي, ک for ك, ھ for ه."""
    return t.translate(str.maketrans({"ي": "ی", "ك": "ک", "ه": "ھ", "ى": "ی"}))


def defanged_words(t, rng):
    def f(m):
        u = m.group(0)
        u = re.sub(r"^https?://", lambda s: rng.choice(["hxxps://", "hxxp[:]//", ""]), u)
        return u.replace(".", rng.choice([" dot ", "(dot)", "[dot]", " نقطة "]))
    return URL.sub(f, t)


def split_link_lines(t, rng):
    def f(m):
        u = m.group(0)
        k = max(1, len(u) // 2)
        return u[:k] + "\n" + u[k:]
    return URL.sub(f, t)


PAD = ("هلا والله كيف الحال عساكم بخير، الجو اليوم حلو والعيال طلعوا البر. اخبارنا طيبة ونسلم عليكم كلكم. "
       "Hope you are all well, the weather is nice and the kids went out. ")


def long_padding(t, rng):
    """The scam sits in the middle of ~3,000 characters of chat."""
    return PAD * 15 + "\n" + t + "\n" + PAD * 15


def everything(t, rng):
    return invisible_mix(homoglyph_links(split_link_lines(spaced_letters(persian_letters(t, rng), rng), rng), rng), rng)


ATTACKS = {
    "original": lambda t, r: t,
    "letters split by spaces": spaced_letters,
    "letters split by dots": dotted_letters,
    "invisible and direction characters": invisible_mix,
    "look-alike letters in links (Cyrillic)": homoglyph_links,
    "Persian/Urdu letter look-alikes": persian_letters,
    "defanged links (dot, hxxp, نقطة)": defanged_words,
    "link split across two lines": split_link_lines,
    "scam buried in 3,000 chars of chat": long_padding,
    "several tricks combined": everything,
}

def attacked_messages(per_attack=12, seed=5):
    """A fixed sample of attacked messages (and the edge inputs) for the Python/JS/Java parity tests."""
    scams, safes = load_sets()
    base = (scams + safes)[:: max(1, len(scams + safes) // per_attack)][:per_attack]
    out = []
    for name, fn in ATTACKS.items():
        if name != "original":
            out += [fn(t, random.Random(seed + i)) for i, t in enumerate(base)]
    return out + EDGE_INPUTS[:-3] + ["ابعث ا ل ر م ز", "v e r i f y", "aｂsher[.]sa", "absher dot sa/pay", "tamara-\nраy.site", "аbsher.sa"]


EDGE_INPUTS = ["", " ", "\n\n\t", "​​", "🎁🎁🎁", "a", "ـــــ", "x" * 20000, "رابط " * 4000, "https://", "...", "٠٥٠٠٠٠٠٠٠٠"]


def run(seed=2026):
    scams, safes = load_sets()
    score = get_scorer()
    results = []
    for name, fn in ATTACKS.items():
        ps = [fn(t, random.Random(seed + i)) for i, t in enumerate(scams)]
        sc = score(ps)
        pn = [fn(t, random.Random(seed + 7 + i)) for i, t in enumerate(safes)] if name not in ("letters split by spaces", "letters split by dots") else None
        sn = score(pn) if pn else None
        missed = [p for p, c in zip(ps, sc) if c["verdict"] == "safe"]
        results.append({"attack": name, "scam_caught": sum(c["verdict"] != "safe" for c in sc) / len(sc),
                        "safe_false_alarm": (sum(c["verdict"] != "safe" for c in sn) / len(sn)) if sn else None,
                        "missed": missed[:3]})
    return results, len(scams), len(safes)


def edge_cases():
    """Each input must score without an error and return a verdict."""
    score = get_scorer()
    return [(repr(t[:20]), score([t])[0]["verdict"]) for t in EDGE_INPUTS]


def main():
    results, ns, nn = run()
    lines = ["# Red-team test: deliberate evasion tricks", "",
             f"Held-out scam messages: **{ns}**, held-out safe messages: **{nn}** (never used in training). Each trick is applied "
             "to every message; we count how many scams are still flagged and whether safe messages start to look like scams.", "",
             "| Evasion trick | Scams still caught | Safe messages falsely flagged |", "|---|---|---|"]
    for r in results:
        fa = "n/a" if r["safe_false_alarm"] is None else f"{r['safe_false_alarm']*100:.0f}%"
        lines.append(f"| {r['attack']} | {r['scam_caught']*100:.0f}% | {fa} |")
        print(f"{r['attack']:42s} caught {r['scam_caught']*100:5.1f}%  false alarm {fa}")
        for m in r["missed"]:
            print("    missed:", m[:160].replace("\n", " / "))
    edges = edge_cases()
    lines += ["", "Inputs that must not crash: " + ", ".join(f"`{t}` → {v}" for t, v in edges), "",
              "Regenerate with `python -m tests.redteam`."]
    (ROOT / "docs/redteam.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("edge inputs:", edges)
    from scripts.runlog import log_run
    worst = min(results[1:], key=lambda r: r["scam_caught"])
    log_run("redteam", "phone scorer (rules + models)", f"{len(ATTACKS) - 1} evasion tricks x {ns} held-out scams",
            {"n": ns, "scams_caught": f"{min(r['scam_caught'] for r in results[1:]) * 100:.1f}% worst trick"},
            note=f"worst: {worst['attack']}; no crash on {len(edges)} odd inputs")


if __name__ == "__main__":
    main()
