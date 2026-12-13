"""Score فَطِن on the held-out context set (data/context_eval/context_eval.csv).

These messages are never used for training. They are written to be tricky: real
sign-in codes that say "never share this", short chat messages that ask for bank
details, normal chats that mention banks or money, and so on.

A message counts as "flagged" when the verdict is suspicious or scam.
Run:  PYTHONPATH=. python scripts/eval_context.py [--engine tfidf|tx|both]
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data/context_eval/context_eval.csv"


def load_rows(path=EVAL):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def report(name, rows, verdicts):
    tp = fp = tn = fn = 0
    per_cat = defaultdict(lambda: [0, 0])
    misses = []
    for r, v in zip(rows, verdicts):
        flagged = v != "safe"
        y = int(r["label"])
        ok = flagged == bool(y)
        per_cat[r["category"]][0] += ok
        per_cat[r["category"]][1] += 1
        if y and flagged: tp += 1
        elif y: fn += 1
        elif flagged: fp += 1
        else: tn += 1
        if not ok:
            misses.append((r["category"], v, r["text"][:90]))
    n = len(rows)
    out = {
        "engine": name, "n": n,
        "accuracy": round((tp + tn) / n, 3),
        "scams_caught": f"{tp}/{tp + fn}",
        "false_alarms": f"{fp}/{fp + tn}",
        "per_category": {k: f"{a}/{b}" for k, (a, b) in sorted(per_cat.items())},
    }
    return out, misses


CLF = ROOT / "model/artifacts/fatin_clf.joblib"
TXDIR = None


def tfidf_verdicts(rows):
    import joblib
    from model.scoring import combine
    from rules.engine import analyze
    bundle = joblib.load(CLF)
    pipe, params = bundle["pipeline"], bundle["params"]
    probs = pipe.predict_proba([r["text"] for r in rows])[:, 1]
    return [combine(float(p), analyze(r["text"])["hits"], params)["verdict"] for r, p in zip(rows, probs)]


def tx_verdicts(rows):
    from model.tx_infer import TxScorer
    s = TxScorer(TXDIR)
    return [s.verdict(r["text"]) for r in rows]


def mix_verdicts(rows):
    """Average of the word model and the context model, blended with the rules like the context model."""
    import joblib
    from model.scoring import combine
    from model.tx_infer import TxScorer
    from rules.engine import analyze
    pipe = joblib.load(CLF)["pipeline"]
    tx = TxScorer(TXDIR)
    texts = [r["text"] for r in rows]
    pw = pipe.predict_proba(texts)[:, 1]
    return [combine((float(a) + tx.prob(t)) / 2, analyze(t)["hits"], tx.params)["verdict"] for t, a in zip(texts, pw)]


def main():
    global CLF, TXDIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="tfidf", choices=["tfidf", "tx", "mix", "both", "all"])
    ap.add_argument("--show-misses", action="store_true")
    ap.add_argument("--set", default=str(EVAL), help="CSV to score (context_eval_2.csv is a second, fresh set)")
    ap.add_argument("--clf", default=str(CLF), help="word model joblib")
    ap.add_argument("--tx", default=None, help="context model folder (default model/tx)")
    a = ap.parse_args()
    CLF, TXDIR = Path(a.clf), a.tx
    rows = load_rows(Path(a.set))
    engines = {"both": ["tfidf", "tx"], "all": ["tfidf", "tx", "mix"]}.get(a.engine, [a.engine])
    for e in engines:
        v = {"tfidf": tfidf_verdicts, "tx": tx_verdicts, "mix": mix_verdicts}[e](rows)
        out, misses = report(e, rows, v)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        if a.show_misses:
            for m in misses:
                print("  MISS", *m)


if __name__ == "__main__":
    main()
