"""Overnight search for the best context model, chosen ONLY on validation data (never the held-out sets).

Trains each setting x seed with model.train_tx (3 at a time on a GPU), writes model/tx_runs/<name>/,
then copies the best by validation accuracy to model/tx and writes model/tx/overnight.json.
Run:  PYTHONPATH=. python scripts/overnight_tx.py [--parallel 3] [--hours 8]
"""
import argparse
import itertools
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASES = ["sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "intfloat/multilingual-e5-small"]
GRID = {"epochs": [3, 5], "lr": [3e-5, 5e-5], "aug": [0.3, 0.6], "vocab": [40000, 60000]}
SEEDS = [2026, 7]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--hours", type=float, default=8)
    a = ap.parse_args()
    env = dict(os.environ, PYTHONPATH=str(ROOT))
    jobs = []
    for base, (ep, lr, aug, voc), seed in itertools.product(BASES, itertools.product(*GRID.values()), SEEDS):
        name = f"{base.split('/')[-1][:12]}_e{ep}_lr{lr:g}_a{aug}_v{voc // 1000}k_s{seed}"
        jobs.append((name, ["--base", base, "--epochs", str(ep), "--lr", str(lr), "--aug", str(aug), "--vocab", str(voc), "--seed", str(seed)]))
    deadline = time.time() + a.hours * 3600
    running, done = [], {}
    summary_path = ROOT / "model/tx_runs/overnight_summary.json"
    while (jobs or running):
        while jobs and len(running) < a.parallel and time.time() < deadline:
            name, args = jobs.pop(0)
            out = ROOT / "model/tx_runs" / name
            if (out / "tx_metrics.json").exists():
                done[name] = json.loads((out / "tx_metrics.json").read_text(encoding="utf-8"))
                continue
            out.mkdir(parents=True, exist_ok=True)
            log = open(out / "train.log", "w", encoding="utf-8")
            running.append((name, out, subprocess.Popen([sys.executable, "-m", "model.train_tx", "--out", str(out), *args],
                                                        cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)))
        if time.time() >= deadline:
            jobs.clear()
        time.sleep(10)
        for item in list(running):
            name, out, p = item
            if p.poll() is not None:
                running.remove(item)
                m = out / "tx_metrics.json"
                done[name] = json.loads(m.read_text(encoding="utf-8")) if p.returncode == 0 and m.exists() else None
                print(time.strftime("%H:%M"), name, "failed" if done[name] is None else done[name]["val_flag_accuracy"], flush=True)
                summary_path.write_text(json.dumps({k: (v and {"val": v["val_flag_accuracy"], "flips": v["int8_vs_fp32_flips"],
                                                              "mb": v["int8_size_mb"]}) for k, v in done.items()}, indent=1), encoding="utf-8")
    ok = {k: v for k, v in done.items() if v}
    best = max(ok, key=lambda k: (ok[k]["val_flag_accuracy"], -ok[k]["int8_vs_fp32_flips"], -ok[k]["int8_size_mb"]))
    dst = ROOT / "model/tx"
    dst.mkdir(exist_ok=True)
    for f in ("fatin_tx.int8.onnx", "tokenizer.json", "fatin_vocab.txt", "fatin_tx_params.json", "tx_metrics.json"):
        shutil.copy2(ROOT / "model/tx_runs" / best / f, dst / f)
    (dst / "overnight.json").write_text(json.dumps({"picked": best, "by": "validation accuracy only", "runs": len(ok)}, indent=1), encoding="utf-8")
    print("picked", best, "-> model/tx")


if __name__ == "__main__":
    main()
