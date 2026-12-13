"""Train the context model with several random seeds (in parallel on a GPU) and keep the best one.

"Best" is decided ONLY on the validation part of the training data (val_flag_accuracy, then the
validation-free test split is not used), never on the held-out context sets.
Run:  PYTHONPATH=. python scripts/train_tx_seeds.py --seeds 2026 7 42 --parallel 3
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[2026, 7, 42])
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--extra", nargs=argparse.REMAINDER, default=[], help="more args for model.train_tx")
    a = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    runs, procs = {}, []
    for seed in a.seeds:
        out = ROOT / f"model/tx_runs/seed{seed}"
        out.mkdir(parents=True, exist_ok=True)
        log = open(out / "train.log", "w", encoding="utf-8")
        cmd = [sys.executable, "-m", "model.train_tx", "--out", str(out), "--seed", str(seed), *a.extra]
        procs.append((seed, out, subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)))
        if len([p for p in procs if p[2].poll() is None]) >= a.parallel:
            procs[-a.parallel][2].wait()
    for seed, out, p in procs:
        p.wait()
        m = out / "tx_metrics.json"
        runs[seed] = json.loads(m.read_text(encoding="utf-8")) if m.exists() and p.returncode == 0 else None
        print(seed, "failed, see" if runs[seed] is None else "val", out / "train.log" if runs[seed] is None else runs[seed]["val_flag_accuracy"])
    ok = {s: r for s, r in runs.items() if r}
    best = max(ok, key=lambda s: (ok[s]["val_flag_accuracy"], -ok[s]["int8_vs_fp32_flips"]))
    dst = ROOT / "model/tx"
    dst.mkdir(exist_ok=True)
    for f in ("fatin_tx.int8.onnx", "tokenizer.json", "fatin_vocab.txt", "fatin_tx_params.json", "tx_metrics.json"):
        shutil.copy2(ROOT / f"model/tx_runs/seed{best}" / f, dst / f)
    summary = {s: {k: r[k] for k in ("val_flag_accuracy", "test_blend", "context_eval", "quantization", "int8_vs_fp32_flips")} for s, r in ok.items()}
    (dst / "seed_runs.json").write_text(json.dumps({"picked": best, "runs": summary}, indent=2), encoding="utf-8")
    print("picked seed", best, "(by validation accuracy) -> model/tx")


if __name__ == "__main__":
    main()
