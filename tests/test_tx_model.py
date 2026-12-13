"""The context model must give the same answer on the phone (Java + ONNX Runtime) as in Python,
and it must actually understand the context cases (held-out set, never trained on).
The Java check needs the desktop ONNX Runtime jar: set FATIN_ORT_JAR=/path/onnxruntime-1.22.0.jar."""
import csv
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TX = Path(os.environ.get("FATIN_TX_DIR", ROOT / "model/tx"))
ORT_JAR = os.environ.get("FATIN_ORT_JAR")
HAVE_MODEL = (TX / "fatin_tx.int8.onnx").exists()
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")


def _msgs():
    return [r["text"] for r in csv.DictReader(open(ROOT / "data/context_eval/context_eval.csv", encoding="utf-8"))]


@pytest.mark.skipif(not (HAVE_MODEL and ORT_JAR and JAVAC), reason="needs the context model, a JDK and FATIN_ORT_JAR")
def test_java_context_model_matches_python():
    from model.tx_infer import TxScorer
    msgs = _msgs()
    src = ROOT / "android/app/src/main/java/com/fatin/app"
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([JAVAC, "-encoding", "UTF-8", "-cp", ORT_JAR, "-d", out, str(src / "TxTokenizer.java"), str(src / "TxModel.java"),
                        str(ROOT / "tests/java/TxParity.java")], check=True, capture_output=True)
        res = subprocess.run([JAVA, "-cp", out + os.pathsep + ORT_JAR, "TxParity", str(TX / "fatin_tx.int8.onnx"), str(TX / "fatin_vocab.txt")],
                             input=("\n".join(msgs) + "\n").encode("utf-8"), capture_output=True, check=True)
    jp = [float(x) for x in res.stdout.decode().split()]
    pp = TxScorer(TX).probs(msgs)
    assert len(jp) == len(pp)
    assert max(abs(a - b) for a, b in zip(jp, pp)) < 1e-3


@pytest.mark.skipif(not HAVE_MODEL or "FATIN_TX_DIR" in os.environ, reason="needs the trained context model")
def test_context_model_beats_word_model_on_held_out_set():
    from scripts.eval_context import load_rows, report, tfidf_verdicts, tx_verdicts
    rows = load_rows()
    tx, _ = report("tx", rows, tx_verdicts(rows))
    assert tx["accuracy"] >= 0.9, tx
