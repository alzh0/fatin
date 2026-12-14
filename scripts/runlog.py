"""One table of every training and test run: results/runs.csv (rendered to results/RUNS.md).

train.py, train_tx.py and eval_context.py call log_run() at the end, so the log fills itself. Only names, sizes,
settings and scores go in: never message text. Rows marked "estimate" were filled in afterwards from notes.

    python scripts/runlog.py        -> rewrite results/RUNS.md from runs.csv
"""
import csv
import datetime
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "results/runs.csv"
MD = ROOT / "results/RUNS.md"
FIELDS = ["date", "commit", "kind", "model", "data", "settings", "test_set", "n", "accuracy", "scams_caught",
          "false_alarms", "f1", "note"]


def _commit():
    try:
        c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return c + ("+changes" if dirty else "")
    except Exception:
        return ""


def from_confusion(cm):
    """[[TN, FP], [FN, TP]] -> accuracy, scams caught, false alarms, f1."""
    (tn, fp), (fn, tp) = cm
    n = tn + fp + fn + tp
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return {"n": n, "accuracy": round((tp + tn) / n, 4) if n else "", "scams_caught": f"{tp}/{tp + fn}",
            "false_alarms": f"{fp}/{fp + tn}", "f1": round(2 * prec * rec / (prec + rec), 4) if prec + rec else 0}


def log_run(kind, model, test_set, scores, data="", settings="", note=""):
    """scores: dict with n, accuracy, scams_caught, false_alarms, f1 (any may be missing)."""
    if isinstance(settings, dict):
        settings = json.dumps(settings, ensure_ascii=False, separators=(",", ":"))
    row = {"date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "commit": _commit(), "kind": kind, "model": model,
           "data": data, "settings": settings, "test_set": test_set, "note": note,
           **{k: scores.get(k, "") for k in ("n", "accuracy", "scams_caught", "false_alarms", "f1")}}
    CSV.parent.mkdir(parents=True, exist_ok=True)
    new = not CSV.exists()
    with open(CSV, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    render()


def render():
    rows = list(csv.DictReader(open(CSV, encoding="utf-8"))) if CSV.exists() else []
    lines = ["# Run log", "", "Every training and test run, newest last. Written by `scripts/runlog.py` (called by the train and "
             "eval scripts). *Scams caught* and *false alarms* count messages flagged as suspicious or scam. Rows whose note says "
             "\"estimate\" were filled in afterwards from working notes.", "",
             "| Date | Commit | Kind | Model | Data | Test set | n | Accuracy | Scams caught | False alarms | F1 | Note |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(k, "")).replace("|", "/") for k in
                                         ("date", "commit", "kind", "model", "data", "test_set", "n", "accuracy", "scams_caught", "false_alarms", "f1", "note")) + " |")
    lines += ["", "Settings for each run are in the `settings` column of `results/runs.csv`."]
    MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    render()
