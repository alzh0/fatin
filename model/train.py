"""Train and evaluate the فَطِن classifier (TF-IDF + Logistic Regression).

    python -m model.train

Outputs
  model/artifacts/fatin_clf.joblib       sklearn pipeline (Python use)
  app/static/model/fatin_model.json      compact model for the phone app
  model/metrics.json                     all test metrics
  docs/confusion_matrix.png              confusion matrices for the README / report
  model/errors_test.csv                  misclassified test messages (for error analysis)
"""
import csv
import json
import time
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

from model.features import analyzer
from model.scoring import DEFAULTS, combine
from rules.engine import analyze, rule_score

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
ART = ROOT / "model/artifacts"
APP_MODEL = ROOT / "app/static/model/fatin_model.json"


def load(split):
    rows = list(csv.DictReader(open(DATA / f"{split}.csv", encoding="utf-8")))
    for r in rows:
        r["label"] = int(r["label"])
    return rows


def make_pipeline(C):
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer=analyzer, sublinear_tf=True, min_df=2, max_features=20000, dtype=np.float64)),
        ("lr", LogisticRegression(alpha=1.0 / C, class_weight="balanced", max_iter=3000)),
    ])


def metrics(y, pred):
    return {
        "n": int(len(y)),
        "accuracy": round(accuracy_score(y, pred), 4),
        "precision": round(precision_score(y, pred, zero_division=0), 4),
        "recall": round(recall_score(y, pred, zero_division=0), 4),
        "f1": round(f1_score(y, pred, zero_division=0), 4),
        "confusion_matrix": confusion_matrix(y, pred, labels=[0, 1]).tolist(),  # [[TN, FP], [FN, TP]]
    }


def main():
    train, test = load("train"), load("test")
    Xtr = [r["text"] for r in train]
    ytr = np.array([r["label"] for r in train])
    Xte = [r["text"] for r in test]
    yte = np.array([r["label"] for r in test])
    print(f"train {len(train)}  test {len(test)}")

    # 1) choose C with 5-fold CV
    skf = StratifiedKFold(5, shuffle=True, random_state=0)
    best = None
    for C in (0.5, 1, 2, 4, 8):
        oof = cross_val_predict(make_pipeline(C), Xtr, ytr, cv=skf, method="predict_proba")[:, 1]
        f1 = f1_score(ytr, oof >= 0.5)
        print(f"  C={C:<4} CV F1={f1:.4f}")
        if best is None or f1 > best[1]:
            best = (C, f1, oof)
    C, cv_f1, oof = best
    print(f"chosen C={C}")

    # 2) tune the classifier/rules weight on out-of-fold predictions (no test data used)
    train_hits = [analyze(t)["hits"] for t in Xtr]
    params = dict(DEFAULTS)
    best_w = None
    for w in np.linspace(0.3, 0.95, 14):
        params["w_classifier"] = float(w)
        pred = np.array([combine(p, h, params)["score"] >= params["suspicious_at"] for p, h in zip(oof, train_hits)])
        f1 = f1_score(ytr, pred)
        if best_w is None or f1 > best_w[1] + 1e-9:
            best_w = (float(w), f1)
    params["w_classifier"] = round(best_w[0], 2)
    print(f"chosen w_classifier={params['w_classifier']}  (CV F1 combined={best_w[1]:.4f})")

    # 3) final fit + test evaluation
    t0 = time.time()
    pipe = make_pipeline(C).fit(Xtr, ytr)
    print(f"fit in {time.time() - t0:.1f}s")
    prob = pipe.predict_proba(Xte)[:, 1]
    test_hits = [analyze(t)["hits"] for t in Xte]
    combined = [combine(p, h, params) for p, h in zip(prob, test_hits)]
    pred_clf = (prob >= 0.5).astype(int)
    pred_rules = np.array([rule_score(h) >= params["suspicious_at"] for h in test_hits]).astype(int)
    pred_comb = np.array([c["score"] >= params["suspicious_at"] for c in combined]).astype(int)

    report = {
        "params": params, "C": C, "cv_f1_classifier": round(cv_f1, 4),
        "train_size": len(train), "test_size": len(test),
        "overall": {"classifier": metrics(yte, pred_clf), "rules": metrics(yte, pred_rules), "combined": metrics(yte, pred_comb)},
        "by_source": {},
        "verdict_counts": {},
    }
    for src in sorted({r["source"] for r in test}):
        idx = [i for i, r in enumerate(test) if r["source"] == src]
        report["by_source"][src] = {
            "classifier": metrics(yte[idx], pred_clf[idx]),
            "rules": metrics(yte[idx], pred_rules[idx]),
            "combined": metrics(yte[idx], pred_comb[idx]),
        }
    for lab in (0, 1):
        vc = {"safe": 0, "suspicious": 0, "scam": 0}
        for c, y in zip(combined, yte):
            if y == lab:
                vc[c["verdict"]] += 1
        report["verdict_counts"]["scam_messages" if lab else "safe_messages"] = vc

    ART.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump({"pipeline": pipe, "params": params}, ART / "fatin_clf.joblib")
    (ROOT / "model/metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    from scripts.runlog import from_confusion, log_run
    for part in ("classifier", "combined"):
        log_run("train", "word model" + (" + rules" if part == "combined" else ""), "test split (1,118 style held-out)",
                from_confusion(report["overall"][part]["confusion_matrix"]), data=f"train {report['train_size']} msgs",
                settings={"C": report.get("C"), **{k: params[k] for k in ("w_classifier", "suspicious_at", "scam_at")}})

    with open(ROOT / "model/errors_test.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source", "label", "score", "verdict", "classifier_prob", "rule_score", "text"])
        for r, c, y in zip(test, combined, yte):
            if (c["score"] >= params["suspicious_at"]) != bool(y):
                w.writerow([r["source"], y, c["score"], c["verdict"], c["classifier_prob"], c["rule_score"], r["text"]])

    export_for_app(pipe, params)
    plot_confusion(report)
    o = report["overall"]
    for k in ("classifier", "rules", "combined"):
        m = o[k]
        print(f"TEST {k:10s} acc={m['accuracy']:.3f} prec={m['precision']:.3f} rec={m['recall']:.3f} f1={m['f1']:.3f} cm={m['confusion_matrix']}")
    for src, v in report["by_source"].items():
        m = v["combined"]
        print(f"  {src:18s} combined acc={m['accuracy']:.3f} prec={m['precision']:.3f} rec={m['recall']:.3f} f1={m['f1']:.3f}")


def export_for_app(pipe, params):
    tfidf, lr = pipe.named_steps["tfidf"], pipe.named_steps["lr"]
    coef = lr.coef_[0]
    vocab = tfidf.vocabulary_
    feats = {}
    for term, i in vocab.items():
        feats[term] = [round(float(tfidf.idf_[i]), 5), round(float(coef[i]), 5)]
    model = {
        "format": "fatin-tfidf-lr-v1",
        "created": time.strftime("%Y-%m-%d"),
        "char_n": [2, 3, 4],
        "sublinear_tf": True,
        "intercept": round(float(lr.intercept_[0]), 6),
        "params": params,
        "features": feats,
    }
    APP_MODEL.parent.mkdir(parents=True, exist_ok=True)
    APP_MODEL.write_text(json.dumps(model, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"exported {len(feats)} features -> {APP_MODEL.relative_to(ROOT)} ({APP_MODEL.stat().st_size/1024:.0f} KB)")


def plot_confusion(report):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
    for ax, key in zip(axes, ("rules", "classifier", "combined")):
        cm = np.array(report["overall"][key]["confusion_matrix"])
        ax.imshow(cm, cmap="Blues")
        for (i, j), v in np.ndenumerate(cm):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=14, color="white" if v > cm.max() / 2 else "black")
        ax.set_xticks([0, 1], ["Safe", "Scam"])
        ax.set_yticks([0, 1], ["Safe", "Scam"])
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
        m = report["overall"][key]
        ax.set_title(f"{key.title()}\nacc {m['accuracy']:.2f} · P {m['precision']:.2f} · R {m['recall']:.2f}")
    fig.suptitle(f"Fatin test set (n={report['test_size']})")
    fig.tight_layout()
    out = ROOT / "docs/confusion_matrix.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150)


if __name__ == "__main__":
    main()
