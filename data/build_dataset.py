"""Build the فَطِن train/test sets from all sources.

Sources (see data/README.md for licenses and citations):
  1. fatin_handwritten  - our own Saudi/Gulf/Middle-East + English messages (has its own held-out split)
  2. saudi_smishing     - Saudi-dialect SMS dataset by M. Alqahtani (GitHub). Split BY TEMPLATE so
                          test messages come from templates never seen in training.
  3. uci_sms_spam       - English SMS Spam Collection (Almeida & Hidalgo, CC BY 4.0), via a GitHub mirror.
  4. fatin_context      - our own made-up context pairs (build_context_train.py), training split only.
  5. private (optional) - data/private/*.csv on the team's own computer (git-ignored, never published):
                          only rows with split=train are used; split=test rows are scored separately.

Run:  python -m data.build_dataset          (downloads raw files once into data/raw/)
"""
import csv
import hashlib
import random
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
OUT = ROOT / "processed"

SOURCES = {
    "saudi_smishing.csv": "https://raw.githubusercontent.com/mahaalqahtani1/Smishing-Detection-for-Saudi-Arabic-SMS/main/saudi_smishing_dataset.csv",
    "uci_sms_spam.tsv": "https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv",
}

TEST_FRACTION = 0.2
UCI_HAM_SAMPLE = 1500  # keep English from dominating the Arabic data


def fetch():
    RAW.mkdir(exist_ok=True)
    for name, url in SOURCES.items():
        p = RAW / name
        if not p.exists():
            print("downloading", name)
            urllib.request.urlretrieve(url, p)


def _bucket(key: str) -> float:
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def load_handwritten():
    rows = csv.DictReader(open(ROOT / "handwritten/fatin_handwritten.csv", encoding="utf-8"))
    return [dict(text=r["text"], label=int(r["label"]), lang=r["lang"], source="fatin_handwritten", split=r["split"]) for r in rows]


def load_context_train():
    """Made-up context pairs (data/handwritten/build_context_train.py), training split only."""
    p = ROOT / "handwritten/fatin_context_train.csv"
    if not p.exists():
        return []
    return [dict(text=r["text"], label=int(r["label"]), lang=r["lang"], source="fatin_context", split="train")
            for r in csv.DictReader(open(p, encoding="utf-8"))]


def load_private():
    """Real messages kept only on the team's computer. Training rows only; the held-out rows are
    scored on their own (scripts/eval_context.py --set data/private/...), never trained on."""
    out = []
    for p in sorted((ROOT / "private").glob("*.csv")):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            if r.get("split") == "train" and r.get("label") in ("0", "1"):
                out.append(dict(text=r["text"], label=int(r["label"]), lang="ar-sa", source="private", split="train"))
    return out


def load_saudi():
    rows = csv.DictReader(open(RAW / "saudi_smishing.csv", encoding="utf-8-sig"))
    out = []
    for r in rows:
        tid = r["template_id"]
        split = "test" if _bucket("tpl:" + tid) < TEST_FRACTION else "train"
        out.append(dict(text=r["text"], label=int(r["label"]), lang="ar-sa", source="saudi_smishing", split=split))
    return out


def load_uci():
    rng = random.Random(7)
    spam, ham = [], []
    for line in open(RAW / "uci_sms_spam.tsv", encoding="utf-8"):
        lab, _, text = line.rstrip("\n").partition("\t")
        (spam if lab == "spam" else ham).append(text)
    ham = rng.sample(ham, min(UCI_HAM_SAMPLE, len(ham)))
    out = []
    for lab, block in ((1, spam), (0, ham)):
        for t in block:
            split = "test" if _bucket("uci:" + t) < TEST_FRACTION else "train"
            out.append(dict(text=t, label=lab, lang="en", source="uci_sms_spam", split=split))
    return out


def main():
    fetch()
    rows = load_handwritten() + load_context_train() + load_private() + load_saudi() + load_uci()
    # de-duplicate on text; a text in both splits is kept in test only
    seen = {}
    for r in rows:
        k = r["text"].strip()
        if k not in seen or r["split"] == "test":
            seen[k] = r
    rows = list(seen.values())
    OUT.mkdir(exist_ok=True)
    fields = ["text", "label", "lang", "source", "split"]
    for split in ("train", "test"):
        part = [r for r in rows if r["split"] == split]
        with open(OUT / f"{split}.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(part)
        by = {}
        for r in part:
            by.setdefault(r["source"], [0, 0])[r["label"]] += 1
        print(f"{split:5s} {len(part):5d} messages  " + "  ".join(f"{s}: {v[1]} scam / {v[0]} safe" for s, v in by.items()))


if __name__ == "__main__":
    main()
