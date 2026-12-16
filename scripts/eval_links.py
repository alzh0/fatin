"""Score فَطِن on the frozen link challenge set (data/golden/link_eval_v1.csv), never used for training or tuning.

Reports, per engine: scam links flagged (suspicious or scam), scam links called Scam, genuine links called Scam,
genuine links called Suspicious, and every miss.
Run:  PYTHONPATH=. python scripts/eval_links.py [--engine tfidf|tx|mix|all] [--set CSV] [--log]
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import eval_context as ec  # noqa: E402

SET = ROOT / "data/golden/link_eval_v1.csv"


def report(name, rows, verdicts):
    c = defaultdict(int)
    per_cat = defaultdict(lambda: [0, 0])
    misses = []
    for r, v in zip(rows, verdicts):
        y = int(r["label"])
        c[(y, v)] += 1
        ok = (v != "safe") if y else (v != "scam")
        strict_ok = (v == "scam") if y else (v == "safe")
        per_cat[r["category"]][0] += strict_ok
        per_cat[r["category"]][1] += 1
        if not strict_ok:
            misses.append(("MISS" if not ok else "weak", r["category"], v, r["text"].replace("\n", " ")[:100]))
    ns = sum(c[(1, v)] for v in ("safe", "suspicious", "scam"))
    ng = sum(c[(0, v)] for v in ("safe", "suspicious", "scam"))
    pct = lambda a, b: f"{a}/{b} ({100 * a / max(b, 1):.0f}%)"  # noqa: E731
    out = {
        "engine": name,
        "scam_flagged": pct(c[(1, "suspicious")] + c[(1, "scam")], ns),
        "scam_called_scam": pct(c[(1, "scam")], ns),
        "genuine_called_scam": pct(c[(0, "scam")], ng),
        "genuine_called_suspicious": pct(c[(0, "suspicious")], ng),
        "per_category_strict": {k: f"{a}/{b}" for k, (a, b) in sorted(per_cat.items())},
    }
    return out, misses


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="all", choices=["tfidf", "tx", "mix", "all"])
    ap.add_argument("--set", default=str(SET))
    ap.add_argument("--clf", default=str(ec.CLF))
    ap.add_argument("--tx", default=None)
    ap.add_argument("--log", action="store_true", help="add this run to results/runs.csv")
    a = ap.parse_args()
    ec.CLF, ec.TXDIR = Path(a.clf), a.tx
    rows = ec.load_rows(Path(a.set))
    for e in (["tfidf", "tx", "mix"] if a.engine == "all" else [a.engine]):
        v = {"tfidf": ec.tfidf_verdicts, "tx": ec.tx_verdicts, "mix": ec.mix_verdicts}[e](rows)
        out, misses = report(e, rows, v)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        for m in misses:
            print(" ", *m)
        if a.log:
            from scripts.runlog import log_run
            log_run("eval", {"tfidf": "word model + rules", "tx": "AI model + rules", "mix": "word + AI + rules (phone)"}[e],
                    Path(a.set).name, out, settings={"clf": Path(a.clf).name, "tx": a.tx or "model/tx"})


if __name__ == "__main__":
    main()
