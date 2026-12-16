"""Second, blind link test set written by a model that writes NO training data (Cohere), so nobody tunes on it.

The label comes from the request (scam or genuine). Saved to data/golden/link_eval_blind.csv; the generator's
test-set filter keeps training rows away from it. Run once:  python scripts/make_blind_link_set.py
"""
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from gen_real_style import LINK_KINDS, LINK_THEMES, api, endpoints, extract_array, lang_of  # noqa: E402
from gen_local_llm import load_key  # noqa: E402

OUTF = ROOT / "data/golden/link_eval_blind.csv"
LANGS = ["formal Arabic", "Saudi Gulf dialect", "English", "Arabic mixed with English words"]


def main():
    ep = [e for e in endpoints([], load_key(), {"cohere": "command-a-plus-05-2026"}) if e[0].startswith("cohere")]
    if not ep:
        sys.exit("no Cohere key")
    _, base, key, model = ep[0]
    rng = random.Random(77)
    rows = []
    for name, label, desc in LINK_KINDS:
        for lang in rng.sample(LANGS, 2):
            theme = rng.choice(LINK_THEMES)
            prompt = (f"Write 5 different {'SCAM' if label else 'GENUINE (safe)'} messages people in Saudi Arabia receive "
                      f"by SMS, WhatsApp or email. Kind: {desc} Theme if it fits: {theme}. Language: {lang}. "
                      "Only fake phone numbers and card endings. Output ONLY a JSON array of 5 strings.")
            try:
                arr = extract_array(api("/chat/completions", key, {"model": model, "temperature": 0.9,
                                                                  "messages": [{"role": "user", "content": prompt}]}, base))
            except Exception as e:
                print(name, "skip", type(e).__name__)
                continue
            rows += [{"text": t.strip(), "label": label, "lang": lang_of(t), "category": name} for t in arr if isinstance(t, str)]
            print(name, lang, len(rows), flush=True)
    with open(OUTF, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["text", "label", "lang", "category"])
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "rows ->", OUTF.name, "(not read by anyone before the final evaluation)")


if __name__ == "__main__":
    main()
