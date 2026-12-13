"""Guardrail: messy text (typos, emoji, hidden characters, broken links...) must not
let scams slip through. See tests/robustness.py and docs/robustness.md."""
from pathlib import Path

import pytest

from tests import robustness

JOBLIB = Path(__file__).resolve().parents[1] / "model/artifacts/fatin_clf.joblib"


@pytest.mark.skipif(not JOBLIB.exists(), reason="needs a trained model")
def test_scams_still_caught_when_text_is_messy():
    results, _, _ = robustness.run()
    for r in results:
        floor = 0.85 if r["perturbation"] == "punctuation removed" else 0.95
        assert r["scam_caught"] >= floor, r
        assert r["safe_false_alarm"] <= 0.15, r
