"""The phone app runs the JavaScript engine; tests and training use Python.
This test checks both engines fire exactly the same rules on real messages."""
import csv
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from rules.engine import analyze

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


def _messages():
    msgs = [r["text"] for r in csv.DictReader(open(ROOT / "data/handwritten/fatin_handwritten.csv", encoding="utf-8"))]
    demo = ROOT / "demo/demo_messages.json"
    if demo.exists():
        msgs += [m["text"] for m in json.loads(demo.read_text(encoding="utf-8"))]
    from tests.redteam import attacked_messages
    return msgs + attacked_messages()


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_python_and_js_engines_agree():
    msgs = _messages()
    script = r"""
const R = require(process.argv[1] + '/app/static/js/rules.js');
const data = require(process.argv[1] + '/rules/fatin_rules.json');
const e = new R.RulesEngine(data);
const msgs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(msgs.map(m => {
  const r = e.analyze(m);
  return {ids: r.hits.map(h => h.rule_id).sort(), matches: r.hits.map(h => h.rule_id + '=' + h.matches.join('|')).sort(), score: R.ruleScore(r.hits)};
})));
"""
    out = subprocess.run([NODE, "-e", script, str(ROOT)], input=json.dumps(msgs), capture_output=True, text=True, encoding="utf-8", check=True)
    js = json.loads(out.stdout)
    from rules.engine import rule_score
    mismatches = []
    for m, j in zip(msgs, js):
        res = analyze(m)
        py_ids = sorted(h["rule_id"] for h in res["hits"])
        py_matches = sorted(h["rule_id"] + "=" + "|".join(h["matches"]) for h in res["hits"])
        if py_ids != j["ids"] or py_matches != j["matches"] or abs(rule_score(res["hits"]) - j["score"]) > 1e-6:
            mismatches.append((m, py_matches, j["matches"]))
    assert not mismatches, mismatches[:3]
