"""The phone app re-implements the classifier in JavaScript.
Check it gives the same probability and the same final score as Python."""
import csv
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
JOBLIB = ROOT / "model/artifacts/fatin_clf.joblib"


def _test_csv():
    """The held-out set is rebuilt locally by `python -m data.build_dataset` and is not in the repo
    (one source has no licence, so we don't redistribute it). Fall back to our own hand-written set."""
    p = ROOT / "data/processed/test.csv"
    return p if p.exists() else ROOT / "data/handwritten/fatin_handwritten.csv"
APP_MODEL = ROOT / "app/static/model/fatin_model.json"


@pytest.mark.skipif(NODE is None or not JOBLIB.exists() or not APP_MODEL.exists(), reason="needs node and a trained model")
def test_js_classifier_matches_python():
    import joblib

    from model.features import analyzer
    from model.scoring import combine
    from rules.engine import analyze

    bundle = joblib.load(JOBLIB)
    pipe, params = bundle["pipeline"], bundle["params"]
    rows = list(csv.DictReader(open(_test_csv(), encoding="utf-8")))[::5]
    msgs = [r["text"] for r in rows]
    script = r"""
const root = process.argv[1];
const R = require(root + '/app/static/js/rules.js');
const C = require(root + '/app/static/js/classifier.js');
const S = require(root + '/app/static/js/scorer.js');
const model = require(root + '/app/static/model/fatin_model.json');
const eng = new R.RulesEngine(require(root + '/rules/fatin_rules.json'));
const clf = new C.Classifier(model);
const msgs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(msgs.map(m => {
  const p = clf.predict(m).prob;
  const c = S.combine(p, eng.analyze(m).hits, model.params);
  return {p, score: c.score, nfeat: C.analyzer(m, model.char_n).length};
})));
"""
    out = subprocess.run([NODE, "-e", script, str(ROOT)], input=json.dumps(msgs), capture_output=True, text=True, encoding="utf-8", check=True)
    js = json.loads(out.stdout)
    py_p = pipe.predict_proba(msgs)[:, 1]
    bad = []
    for m, j, p in zip(msgs, js, py_p):
        py_score = combine(float(p), analyze(m)["hits"], params)["score"]
        if abs(j["p"] - p) > 1e-3 or abs(j["score"] - py_score) > 1 or j["nfeat"] != len(analyzer(m)):
            bad.append((m[:60], p, j))
    assert not bad, bad[:3]
