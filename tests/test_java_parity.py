"""The Android background alert uses a Java port of the detector.
Compile it with plain javac and check it matches the Python reference."""
import csv
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")
JOBLIB = ROOT / "model/artifacts/fatin_clf.joblib"


def _test_csv():
    """The held-out set is rebuilt locally by `python -m data.build_dataset` and is not in the repo
    (one source has no licence, so we don't redistribute it). Fall back to our own hand-written set."""
    p = ROOT / "data/processed/test.csv"
    return p if p.exists() else ROOT / "data/handwritten/fatin_handwritten.csv"


@pytest.mark.skipif(not (JAVAC and JAVA and JOBLIB.exists()), reason="needs a JDK and a trained model")
def test_java_engine_matches_python():
    import joblib

    from model.scoring import combine
    from rules.engine import analyze

    bundle = joblib.load(JOBLIB)
    msgs = [r["text"] for r in csv.DictReader(open(ROOT / "data/handwritten/fatin_handwritten.csv", encoding="utf-8"))]
    msgs += [r["text"] for r in list(csv.DictReader(open(_test_csv(), encoding="utf-8")))[::7]]
    from tests.redteam import attacked_messages
    msgs += attacked_messages()
    src = ROOT / "android/app/src/main/java/com/fatin/app"
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([JAVAC, "-encoding", "UTF-8", "-d", out, str(src / "MiniJson.java"), str(src / "FatinEngine.java"), str(ROOT / "tests/java/Parity.java")], check=True, capture_output=True)
        res = subprocess.run([JAVA, "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-cp", out, "Parity", str(ROOT / "rules/fatin_rules.json"), str(ROOT / "app/static/model/fatin_model.json")],
                             input=json.dumps(msgs), capture_output=True, text=True, encoding="utf-8", check=True)
    lines = res.stdout.rstrip("\n").split("\n")
    assert len(lines) == len(msgs)
    bad = []
    from model.scoring import window_prob
    probs = [window_prob(m, lambda t: float(bundle["pipeline"].predict_proba([t])[0, 1])) for m in msgs]  # long messages: windows, as on the phone
    for m, line, p in zip(msgs, lines, probs):
        score, verdict, jp, hits = line.split("\t")
        r = analyze(m)
        py_hits = ";;".join(sorted((h["rule_id"] + "=" + "|".join(h["matches"])).replace("\n", "\\n") for h in r["hits"]))
        c = combine(float(p), r["hits"], bundle["params"])
        if hits != py_hits or abs(float(jp) - p) > 1e-3 or abs(int(score) - c["score"]) > 1:
            bad.append((m[:50], hits, py_hits, jp, p, score, c["score"]))
    assert not bad, bad[:3]
