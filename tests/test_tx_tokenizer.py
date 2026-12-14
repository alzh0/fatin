"""The phone's Java tokenizer (TxTokenizer.java) must produce exactly the same ids as the
HF tokenizer the context model was trained with (model/tx/tokenizer.json)."""
import csv
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TX = Path(os.environ.get("FATIN_TX_DIR", ROOT / "model/tx"))
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")

EXTRA = [
    "  مرحبا   بك\n\nفي  فطن  ", "ＦＵＬＬＷＩＤＴＨ ｔｅｘｔ ١٢٣", "ﻻ تشارك الرمز ﷺ", "emoji 😀👍🏽 test ❤️",
    "日本語 and русский mixed with عربي", "tabs\tand\u00a0nbsp\u200bzero width", "", "   ", "a" * 600,
    "http://bit.ly/3xRk9Q?x=1&y=2", "مـــرحـــبـــا", "Café naïve résumé",
]


@pytest.mark.skipif(not (JAVAC and JAVA and (TX / "fatin_vocab.txt").exists()), reason="needs a JDK and the context model")
def test_java_tokenizer_matches_hf():
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(TX / "tokenizer.json"))
    tok.enable_truncation(128)
    msgs = [r["text"] for r in csv.DictReader(open(ROOT / "data/handwritten/fatin_handwritten.csv", encoding="utf-8"))]
    msgs += [r["text"] for r in csv.DictReader(open(ROOT / "data/context_eval/context_eval.csv", encoding="utf-8"))]
    msgs += EXTRA
    src = ROOT / "android/app/src/main/java/com/fatin/app"
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([JAVAC, "-encoding", "UTF-8", "-d", out, str(src / "TxTokenizer.java"), str(ROOT / "tests/java/TokParity.java")], check=True, capture_output=True)
        stdin = "\n".join(m.replace("\n", "\\n").replace("\t", "\\t") for m in msgs) + "\n"
        res = subprocess.run([JAVA, "-cp", out, "TokParity", str(TX / "fatin_vocab.txt")], input=stdin.encode("utf-8"), capture_output=True, check=True)
    lines = res.stdout.decode("utf-8").rstrip("\n").split("\n")
    assert len(lines) == len(msgs)
    bad = [(m[:40], line, tok.encode(m).ids) for m, line in zip(msgs, lines) if [int(x) for x in line.split()] != tok.encode(m).ids]
    assert not bad, (len(bad), bad[:3])


def test_java_tokenizer_has_no_android_unsupported_regex_flags():
    # Android's regex engine rejects (?U) (UNICODE_CHARACTER_CLASS); desktop Java accepts it.
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "android/app/src/main/java/com/fatin/app/TxTokenizer.java").read_text(encoding="utf-8")
    assert "(?U)" not in src
