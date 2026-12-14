"""Sender checks: a brand message from a personal number, or an unknown number asking for money or codes, raises the
risk. A sender name can be faked, so nothing about the sender ever lowers it. Python and the phone (Java) must agree."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from rules.engine import analyze, is_phone_number

ROOT = Path(__file__).resolve().parents[1]
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")

CASES = [
    ("مصرف الراجحي: تم ايقاف بطاقتك، حدث بياناتك", "sms", "+966500000001", {"sender_brand_from_number"}),
    ("مصرف الراجحي: تم ايقاف بطاقتك، حدث بياناتك", "sms", "AlRajhiBank", set()),
    ("هذا رقمي الجديد، حول لي 300 ريال بسرعه", "whatsapp", "+966 50 000 0002", {"sender_unknown_number_request"}),
    ("هذا رقمي الجديد، حول لي 300 ريال بسرعه", "whatsapp", "أخوي فهد", set()),
    ("هلا كيفك؟ نتقابل الساعة ٨", "whatsapp", "+966500000003", set()),
    ("ارسل الرمز اللي وصلك ضروري", "sms", "٠٥٠٠٠٠٠٠٠٤", {"sender_unknown_number_request"}),
    ("مصرف الراجحي: تم ايقاف بطاقتك", "email", "+966500000001", set()),
    ("مصرف الراجحي: تم ايقاف بطاقتك", None, None, set()),
]
SENDER_IDS = {"sender_brand_from_number", "sender_unknown_number_request"}


def test_phone_number_detection():
    assert is_phone_number("+966 50 000 0000") and is_phone_number("0500000000") and is_phone_number("٠٥٠٠٠٠٠٠٠٠")
    assert not is_phone_number("STC") and not is_phone_number("AlRajhiBank") and not is_phone_number("أمي") and not is_phone_number("900")


def test_sender_rules_python():
    for text, ch, snd, want in CASES:
        got = {h["rule_id"] for h in analyze(text, ch, snd)["hits"]} & SENDER_IDS
        assert got == want, (text, ch, snd, got)


def test_sender_never_lowers_risk():
    from rules.engine import rule_score
    for text, ch, snd, _ in CASES:
        assert rule_score(analyze(text, ch, snd)["hits"]) >= rule_score(analyze(text)["hits"])


@pytest.mark.skipif(not (JAVAC and JAVA), reason="needs a JDK")
def test_sender_rules_java_matches_python():
    src = ROOT / "android/app/src/main/java/com/fatin/app"
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([JAVAC, "-encoding", "UTF-8", "-d", out, str(src / "MiniJson.java"), str(src / "FatinEngine.java"),
                        str(ROOT / "tests/java/SenderCheck.java")], check=True, capture_output=True)
        res = subprocess.run([JAVA, "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-cp", out, "SenderCheck",
                              str(ROOT / "rules/fatin_rules.json"), str(ROOT / "app/static/model/fatin_model.json")],
                             input=json.dumps([[t, c, s] for t, c, s, _ in CASES]), capture_output=True, text=True, encoding="utf-8", check=True)
    for (t, c, s, _), line in zip(CASES, res.stdout.rstrip("\n").split("\n")):
        py = ",".join(sorted(h["rule_id"] for h in analyze(t, c, s)["hits"]))
        assert line == py, (t, c, s, line, py)
