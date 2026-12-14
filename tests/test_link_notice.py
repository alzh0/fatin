"""The background "check this link before opening" notice: unknown links get it,
official and everyday sites never do, and shop names in bank SMS are not links."""
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")
SRC = ROOT / "android/app/src/main/java/com/fatin/app"

CASES = [
    ("حدث بياناتك من الرابط https://absher-update.info/login", 1),
    ("شوف هذا https://bit.ly/3xYz", 1),
    ("http://example-shop.com/deal", 1),
    ("ادخل WWW.PAY-NOW.XYZ/LOGIN", 1),
    ("تم شحن رصيدك. للتفاصيل https://my.stc/home", 0),
    ("ادخل https://www.absher.sa", 0),
    ("للاطلاع على المخالفة يرجى زيارة منصة إيفاء: Efaa.sa", 0),
    ("https://my.stc./Ab12Cd34", 0),
    ("فعّل الآن: https://watch.stctv.com/offers", 0),
    ("شوف المقطع https://youtu.be/xyz789", 0),
    ("https://vt.tiktok.com/AbCdEf12/", 0),
    ("شراء انترنت\nلدى:GAMESTORE.COM 1234", 0),
    ("هلا كيفك تعال بكرة", 0),
]


@pytest.mark.skipif(not (JAVAC and JAVA), reason="needs a JDK")
def test_link_notice():
    with tempfile.TemporaryDirectory() as out:
        subprocess.run([JAVAC, "-encoding", "UTF-8", "-d", out, str(SRC / "MiniJson.java"), str(SRC / "FatinEngine.java"),
                        str(ROOT / "tests/java/LinkNotice.java")], check=True, capture_output=True)
        inp = "".join(t.replace("\n", "\\n") + "\n" for t, _ in CASES)
        res = subprocess.run([JAVA, "-Dfile.encoding=UTF-8", "-cp", out, "LinkNotice", str(ROOT / "rules/fatin_rules.json"),
                              str(ROOT / "app/static/model/fatin_model.json")], input=inp.encode("utf-8"), capture_output=True, check=True)
        got = [int(x) for x in res.stdout.decode().split()]
    assert got == [want for _, want in CASES], list(zip([t for t, _ in CASES], got))
