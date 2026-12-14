"""Robustness check: does فَطِن still catch scams when the text is messy?

Takes every held-out scam message from the hand-written test split and the demo set,
applies realistic perturbations scammers (and normal people) use, and measures how
many are still flagged (Suspicious or Scam). Also checks that perturbing SAFE
messages does not make them look like scams.

    python -m tests.robustness            -> prints a table and writes docs/robustness.md
"""
import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ZW = "​"  # zero-width space


def typo(t, rng):
    """Swap two neighbouring letters in ~1 of 6 words (keeps links intact)."""
    words = t.split(" ")
    for i, w in enumerate(words):
        if len(w) > 3 and "." not in w and rng.random() < 0.17:
            j = rng.randrange(len(w) - 1)
            words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    return " ".join(words)


def emoji(t, rng):
    parts = t.split(" ")
    for _ in range(3):
        parts.insert(rng.randrange(len(parts) + 1), rng.choice(["🎁", "⚠️", "🔥", "✅", "💰", "‼️", "📦"]))
    return " ".join(parts)


def elongate(t, rng):
    """Stretch Arabic words like عاااجل / مبروووك."""
    def stretch(m):
        w = m.group(0)
        k = rng.randrange(1, len(w))
        return w[:k] + w[k - 1] * 3 + w[k:]
    return re.sub(r"[ء-ي]{4,}", lambda m: stretch(m) if rng.random() < 0.3 else m.group(0), t)


def tashkeel_tatweel(t, rng):
    out = []
    for c in t:
        out.append(c)
        if "ء" <= c <= "ي" and rng.random() < 0.25:
            out.append(rng.choice(["َ", "ِ", "ُ", "ّ", "ــ"]))
    return "".join(out)


def zero_width(t, rng):
    return "".join(c + (ZW if c.isalpha() and rng.random() < 0.2 else "") for c in t)


def digits_ar(t, rng):
    return t.translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


def obfuscate_link(t, rng):
    """Break links the way scammers do to dodge filters: hxxp, [.] , spaces."""
    def f(m):
        u = m.group(0)
        style = rng.choice(["hxxp", "brackets", "spaces"])
        if style == "hxxp":
            return u.replace("https://", "hxxps://").replace("http://", "hxxp://") if u.startswith("http") else "hxxp://" + u
        if style == "brackets":
            return u.replace(".", "[.]")
        return u.replace(".", " . ")
    return re.sub(r"(?:https?://)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/\S*)?", f, t)


def upper_mix(t, rng):
    return "".join(c.upper() if c.isascii() and c.isalpha() and rng.random() < 0.5 else c for c in t)


def no_spaces_punct(t, rng):
    return re.sub(r"[،,.!؟?:]", "", t)


PERTURBATIONS = {
    "original": lambda t, r: t,
    "typos": typo,
    "emoji": emoji,
    "elongated letters": elongate,
    "diacritics + tatweel": tashkeel_tatweel,
    "zero-width characters": zero_width,
    "Arabic-Indic digits": digits_ar,
    "obfuscated links": obfuscate_link,
    "random UPPER/lower": upper_mix,
    "punctuation removed": no_spaces_punct,
    "all combined": lambda t, r: obfuscate_link(emoji(typo(elongate(tashkeel_tatweel(t, r), r), r), r), r),
}


def load_sets():
    rows = [r for r in csv.DictReader(open(ROOT / "data/handwritten/fatin_handwritten.csv", encoding="utf-8")) if r["split"] == "test"]
    scams = [r["text"] for r in rows if r["label"] == "1"]
    safes = [r["text"] for r in rows if r["label"] == "0"]
    for d in json.loads((ROOT / "demo/demo_messages.json").read_text(encoding="utf-8")):
        (scams if d["expected"] == "scam" else safes).append(d["text"])
    return scams, safes


def get_scorer():
    """The phone's scorer: word model + context model averaged when model/tx exists, else the word model."""
    import joblib
    if (ROOT / "model/tx/fatin_tx.int8.onnx").exists():
        from model.tx_infer import TxScorer
        tx = TxScorer()
        word = joblib.load(ROOT / "model/artifacts/fatin_clf.joblib")["pipeline"]
        wp = lambda t: float(word.predict_proba([t])[0, 1])  # noqa: E731
        return lambda texts: [tx.result(t, wp) for t in texts]

    from model.scoring import combine, window_prob
    from rules.engine import analyze

    bundle = joblib.load(ROOT / "model/artifacts/fatin_clf.joblib")
    pipe, params = bundle["pipeline"], bundle["params"]

    def score(texts):
        wp = lambda t: float(pipe.predict_proba([t])[0, 1])  # noqa: E731
        return [combine(window_prob(t, wp), analyze(t)["hits"], params) for t in texts]
    return score


def run(seed=2026):
    scams, safes = load_sets()
    score = get_scorer()
    results = []
    for name, fn in PERTURBATIONS.items():
        rng = random.Random(seed)
        ps = [fn(t, rng) for t in scams]
        rng = random.Random(seed + 1)
        pn = [fn(t, rng) for t in safes]
        sc = score(ps)
        sn = score(pn)
        caught = sum(c["verdict"] != "safe" for c in sc) / len(sc)
        false_alarm = sum(c["verdict"] != "safe" for c in sn) / len(sn)
        avg = sum(c["score"] for c in sc) / len(sc)
        results.append({"perturbation": name, "scam_caught": caught, "safe_false_alarm": false_alarm, "avg_scam_score": avg,
                        "example": ps[0]})
    return results, len(scams), len(safes)


def main():
    results, ns, nn = run()
    lines = [
        "# Robustness test: messy messages",
        "",
        f"Held-out scam messages: **{ns}** · held-out safe messages: **{nn}** (hand-written test split + demo set; never used in training).",
        "Each message is perturbed the way real scammers and real people write; we check how many scams are still flagged (Suspicious or Scam)",
        "and whether safe messages start triggering false alarms.",
        "",
        "| Perturbation | Scams still caught | Safe messages falsely flagged | Avg. scam score |",
        "|---|---|---|---|",
    ]
    for r in results:
        lines.append(f"| {r['perturbation']} | {r['scam_caught']*100:.0f}% | {r['safe_false_alarm']*100:.0f}% | {r['avg_scam_score']:.0f} |")
    lines += ["", "Example (first scam message, all perturbations combined):", "", "```", results[-1]["example"], "```", "",
              "Regenerate with `python -m tests.robustness`."]
    out = ROOT / "docs/robustness.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for r in results:
        print(f"{r['perturbation']:24s} caught {r['scam_caught']*100:5.1f}%   false alarm {r['safe_false_alarm']*100:5.1f}%   avg {r['avg_scam_score']:.0f}")
    print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
