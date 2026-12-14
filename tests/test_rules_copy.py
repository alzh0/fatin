"""The app ships app/static/rules/fatin_rules.json; it must match the source rules file."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_app_rules_copy_matches_source():
    src = (ROOT / "rules/fatin_rules.json").read_bytes()
    app = (ROOT / "app/static/rules/fatin_rules.json").read_bytes()
    assert src == app, "run: cp rules/fatin_rules.json app/static/rules/fatin_rules.json"
