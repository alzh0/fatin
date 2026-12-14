"""Evidence table: every model version scored on the SAME frozen sets, side by side (for the README and pitch).

Sets (never trained or tuned on): the golden set (data/golden/golden_v1.csv, with tag and language columns) and, when
present, the real held-out messages in data/private/eval_real_test.csv (only counts are written, never text), plus the
red-team evasion test. All versions are scored with today's code (rules and text cleanup), so the table compares models.

    python scripts/evidence_table.py \\
        --version "v0 rules only:none:none" \\
        --version "v1 word model:model/artifacts_v1/fatin_clf.joblib:none" \\
        --version "v2 word + AI:model/artifacts_v1/fatin_clf.joblib:model/tx" \\
        --version "v3 + real data, new generation, text cleanup:model/artifacts/fatin_clf.joblib:model/tx_real"
Writes results/evidence.md and adds rows to results/runs.csv.
"""
import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

GOLDEN = ROOT / "data/golden/golden_v1.csv"
REAL = ROOT / "data/private/eval_real_test.csv"


def make_scorer(clf, tx):
    from model.scoring import DEFAULTS, combine, window_prob
    from rules.engine import analyze
    if clf == "none":
        params = {**DEFAULTS, "w_classifier": 0.0}
        return lambda t: combine(0.0, analyze(t)["hits"], params)["verdict"]
    import joblib
    bundle = joblib.load(ROOT / clf)
    pipe = bundle["pipeline"]
    wp = lambda t: float(pipe.predict_proba([t])[0, 1])  # noqa: E731
    if tx == "none":
        return lambda t: combine(window_prob(t, wp), analyze(t)["hits"], bundle["params"])["verdict"]
    from model.tx_infer import TxScorer
    s = TxScorer(ROOT / tx)
    return lambda t: s.result(t, wp)["verdict"]


def counts(rows, verdicts):
    tp = fp = tn = fn = 0
    for r, v in zip(rows, verdicts):
        y, f = r["label"] == "1", v != "safe"
        tp += y and f
        fn += y and not f
        fp += f and not y
        tn += not f and not y
    return tp, fn, fp, tn


def acc(rows, verdicts, keep=lambda r: True):
    sel = [(r, v) for r, v in zip(rows, verdicts) if keep(r)]
    if not sel:
        return "–", 0
    tp, fn, fp, tn = counts(*zip(*sel))
    return f"{100 * (tp + tn) / len(sel):.0f}%", len(sel)


def redteam_worst(score):
    from tests import redteam
    scams, _ = redteam.load_sets()
    worst = 1.0
    for name, fn in redteam.ATTACKS.items():
        ps = [fn(t, random.Random(2026 + i)) for i, t in enumerate(scams)]
        worst = min(worst, sum(score(p) != "safe" for p in ps) / len(ps))
    return f"{100 * worst:.0f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", action="append", required=True, help="name:word joblib or none:AI model folder or none")
    ap.add_argument("--no-redteam", action="store_true")
    a = ap.parse_args()
    golden = list(csv.DictReader(open(GOLDEN, encoding="utf-8")))
    real = list(csv.DictReader(open(REAL, encoding="utf-8"))) if REAL.exists() else []
    head = ["Version", f"Golden overall (n={len(golden)})"]
    if real:
        head.append(f"Real messages (n={len(real)}): false alarms / scams caught")
    for lang in ("ar", "en", "mixed"):
        head.append(f"{ {'ar': 'Arabic', 'en': 'English', 'mixed': 'Mixed'}[lang]} (n={sum(r['lang'] == lang for r in golden)})")
    head += [f"Adversarial (n={sum(r['tag'] == 'adversarial' for r in golden)})",
             f"Out of scope (n={sum(r['tag'] == 'out_of_scope' for r in golden)})", "Scam recall (golden)", "False-alarm rate (golden)"]
    if not a.no_redteam:
        head.append("Red-team: worst trick")
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    from scripts.runlog import log_run
    for spec in a.version:
        name, clf, tx = spec.rsplit(":", 2)
        score = make_scorer(clf, tx)
        gv = [score(r["text"]) for r in golden]
        tp, fn, fp, tn = counts(golden, gv)
        cells = [name, acc(golden, gv)[0]]
        if real:
            rv = [score(r["text"]) for r in real]
            rtp, rfn, rfp, rtn = counts(real, rv)
            cells.append(f"{rfp}/{rfp + rtn} · {rtp}/{rtp + rfn}")
            log_run("eval", name, "real held-out (private, counts only)", {"n": len(real), "scams_caught": f"{rtp}/{rtp + rfn}",
                                                                            "false_alarms": f"{rfp}/{rfp + rtn}"}, note="evidence table")
        for lang in ("ar", "en", "mixed"):
            cells.append(acc(golden, gv, lambda r, l=lang: r["lang"] == l)[0])
        cells += [acc(golden, gv, lambda r: r["tag"] == "adversarial")[0], acc(golden, gv, lambda r: r["tag"] == "out_of_scope")[0],
                  f"{tp}/{tp + fn}", f"{fp}/{fp + tn}"]
        if not a.no_redteam:
            cells.append(redteam_worst(score))
        log_run("eval", name, "golden_v1", {"n": len(golden), "accuracy": round((tp + tn) / len(golden), 4),
                                            "scams_caught": f"{tp}/{tp + fn}", "false_alarms": f"{fp}/{fp + tn}"}, note="evidence table")
        lines.append("| " + " | ".join(cells) + " |")
        print(lines[-1], flush=True)
    out = ROOT / "results/evidence.md"
    out.write_text("# Evidence: every version on the same frozen test sets\n\n" + "\n".join(lines) +
                   "\n\nAll versions are scored with today's rules and text cleanup; the sets were never used for training or tuning.\n",
                   encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
