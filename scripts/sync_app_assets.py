"""Copy the shared rules and demo messages into the phone app folder.
Run after editing rules/fatin_rules.json or demo/demo_messages.json:
    python -m scripts.sync_app_assets
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app/static"
COPIES = {
    ROOT / "rules/fatin_rules.json": STATIC / "rules/fatin_rules.json",
    ROOT / "demo/demo_messages.json": STATIC / "demo/demo_messages.json",
}


def main():
    for src, dst in COPIES.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        print(f"copied {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")
    if not (STATIC / "model/fatin_model.json").exists():
        print("WARNING: app/static/model/fatin_model.json missing - run `python -m model.train`")


if __name__ == "__main__":
    main()
