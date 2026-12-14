"""Guardrail: deliberate evasion tricks (split letters, invisible characters, look-alike letters, defanged links,
scams buried in long chats) must not let scams through, and odd inputs must not crash. See tests/redteam.py."""
from pathlib import Path

import pytest

from tests import redteam

JOBLIB = Path(__file__).resolve().parents[1] / "model/artifacts/fatin_clf.joblib"


@pytest.mark.skipif(not JOBLIB.exists(), reason="needs a trained model")
def test_evasion_tricks_still_caught():
    results, _, _ = redteam.run()
    for r in results:
        assert r["scam_caught"] >= 0.95, r
        if r["safe_false_alarm"] is not None and not r["attack"].startswith("look-alike letters"):
            assert r["safe_false_alarm"] <= 0.05, r


@pytest.mark.skipif(not JOBLIB.exists(), reason="needs a trained model")
def test_odd_inputs_do_not_crash():
    for text, verdict in redteam.edge_cases():
        assert verdict in ("safe", "suspicious", "scam"), text


def test_normalization_undoes_tricks():
    from rules.engine import analyze, normalize
    assert normalize("ابعث ا ل ر م ز اللي جاك") == "ابعث الرمز اللي جاك"
    assert normalize("v e r i f y your account") == "verify your account"
    assert normalize("عطنی حقک") == "عطني حقك"
    assert normalize("a⁦b‪c️d᠎") == "abcd"
    assert normalize("hxxps://stc-pay[.]com") == "https://stc-pay.com"
    assert normalize("t نقطة ly/abc") == "t.ly/abc"
    assert normalize("stc-pay dot com") == "stc-pay.com"
    assert normalize("tamara-\npay.site") == "tamara-pay.site"
    assert normalize("I'll be there on the dot at 5") == "i'll be there on the dot at 5"  # not a link
    # a look-alike letter makes even the real address untrusted
    flags = [f for u in analyze("ادخل аbsher.sa الآن")["urls"] for f in u["flags"]]
    assert "url_punycode" in flags and "url_official" not in flags
    assert "url_official" in [f for u in analyze("ادخل absher.sa")["urls"] for f in u["flags"]]
